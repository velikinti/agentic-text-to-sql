import jwt
import uuid
import requests
import traceback
import uvicorn
from datetime import datetime, timezone, timedelta
from threading import Lock
from typing import Dict
from utility import (
    hash_refresh_token,
    issue_tokens,
)
from settings import settings


from schemas import LoginRequest, RefreshRequest, TokenResponse, LogoutRequest


from fastapi import FastAPI, HTTPException, Header, status, Form, File, UploadFile, Depends
from fastapi.security import HTTPBearer
from fastapi.openapi.utils import get_openapi
from pwdlib import PasswordHash

from db.crud.user_data_table import create_user, get_user_by_username
from db.crud.user_session_table import (create_session, get_session_by_access_token, update_session, 
                                        delete_session, get_session_by_refresh_token_hash)

from agents.query_analyzer import QueryAnalyzer
from agents.schema_retriever import SchemaRetriever
from agents.sql_generator import SQLGenerator
from graph.state import TextToSQLState
from graph.workflow import build_validation_workflow

from langgraph.types import Command


# --------------------------------------------------
# Configuration
# --------------------------------------------------

app = FastAPI(title="Authentication API", version="1.0.0")

SECRET_KEY = settings.jwt_secret_key.get_secret_value()
if not SECRET_KEY:
    raise RuntimeError("Set the JWT_SECRET_KEY environment variable.")

ALGORITHM = settings.jwt_algorithm

bearer_scheme = HTTPBearer(auto_error=False)

refresh_sessions: Dict[str, dict] = {}
sessions_lock = Lock()




graph = build_validation_workflow()



# Chat API
@app.post("/api/chat")
async def chat_endpoint(
    username: str = Form(...),
    query: str = Form(None),
    request_id: str = Form(None),
    clarification_response: str = Form(None),
    human_action: str = Form(None),
    edited_sql: str = Form(None),
    feedback: str = Form(None)
):
    try:
        # Step 1: Prepare workflow config
        if request_id:
            config = {
                "configurable": {
                    "thread_id": request_id
                }
            }

            # Resume an existing workflow
            if clarification_response:
                resume_value = clarification_response
            elif human_action:
                human_action = human_action.strip().lower()

                if human_action not in ["approve", "edit", "reject"]:
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid action. Use approve, edit, or reject."
                    )
                
                if human_action == "edit" and not edited_sql:
                    raise HTTPException(
                        status_code=400,
                        detail="Edited SQL is required for edit action."
                    )

                if human_action == "reject" and not feedback:
                    raise HTTPException(
                        status_code=400,
                        detail="Feedback is required for reject action."
                    )

                resume_value = {
                    "action": human_action,
                    "edited_sql": edited_sql,
                    "feedback": feedback
                }

            else:
                raise HTTPException(
                    status_code=400,
                    detail="Provide clarification_response or human_action."
                )

            workflow_result = graph.invoke(
                Command(resume=resume_value),
                config=config
            )
        else:
            # Start a new workflow
            if not query:
                raise HTTPException(
                    status_code=400,
                    detail="Query is required."
                )

            request_id = str(uuid.uuid4())

            config = {
                "configurable": {
                    "thread_id": request_id
                }
            }

            initial_state = {
                "user_query": query,

                "needs_clarification": False,
                "clarification_question": None,
                "clarification_response": None,
                "clarification_count": 0,
                "analysis": None,

                "retrieved_schema": {},
                "database_schema": {},

                "generated_sql": "",
                "validation_errors": [],
                "is_valid": False,
                "retry_count": 0,

                "human_feedback": None,
                "human_decision": None,
                "approved": False,
                "status": "pending",

                "execution_results": None,
                "execution_status": None,
                "execution_error": None,

                "final_response": None
            }

            workflow_result = graph.invoke(
                initial_state,
                config=config
            )
        print(f"Workflow Result: {workflow_result}")


        # Step 2: Handle clarification HITL
        if workflow_result.get("__interrupt__"):
            for item in workflow_result["__interrupt__"]:
                interrupt_data = item.value
                if interrupt_data.get("type") == "clarification":
                    return {
                        "status": "needs_clarification",
                        "request_id": request_id,
                        "original_query": interrupt_data["original_query"],
                        "clarification_question": interrupt_data["question"]
                    }

                # SQL human-review interrupt
                return {
                    "status": "needs_human_review",
                    "request_id": request_id,
                    "message": interrupt_data.get("message"),
                    "generated_sql": interrupt_data.get("generated_sql"),
                    "is_valid": interrupt_data.get("is_valid"),
                    "validation_errors": interrupt_data.get("validation_errors"),
                    "retry_count": interrupt_data.get("retry_count"),
                    "allowed_actions": interrupt_data.get("allowed_actions")
                }

        # Step 3: Handle clarification limit
        if workflow_result.get("needs_clarification"):
            return {
                "status": "clarification_limit_reached",
                "request_id": request_id,
                "clarification_question": workflow_result.get(
                    "clarification_question"
                )
            }


        # # Step 4: Handle SQL approval HITL
        # workflow_result = handle_human_approval(
        #     graph,
        #     workflow_result,
        #     config
        # )

        print(f"Final Workflow Result: {workflow_result}")

        # Step 5: Return final response
        return {
            "status": workflow_result.get("status"),
            "request_id": request_id,
            "query": workflow_result.get("user_query"),
            "analysis": workflow_result.get("analysis"),
            "retrieved_schema": workflow_result.get("retrieved_schema"),
            "generated_sql": workflow_result.get("generated_sql"),
            "response": workflow_result.get("final_response")
        }

    except HTTPException:
        print(f"Chat API error: {e}")
        traceback.print_exc()
        raise

    except Exception as e:
        print(f"Chat API error: {e}")
        print(f"Chat API error: {e}")
        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# --------------------------------------------------
# API 1: Login
# --------------------------------------------------

@app.post("/api/auth/login",response_model=TokenResponse,)
def login(
    request: LoginRequest,
):
    try:
        print(f"Login Request: {request}")
        username = request.username.lower()
        password = request.password

        print(f"Username: {username}, \nPassword: {password}")

        # Fetch user from the database
        user_data = get_user_by_username(username)
        print(f"User Data: {user_data}")
        if not user_data:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username",
            )
        # Verify password
        password_hasher = PasswordHash.recommended()
        if not password_hasher.verify(password, user_data.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid password",
            )

        tokens = issue_tokens(username)

        # Hash the refresh token before storing it in the database
        refresh_token_hash = hash_refresh_token(tokens.refresh_token)
        expires_at = settings.access_token_expire_minutes

        # Store the token details in db
        create_session(
            username=username,
            access_token=tokens.access_token,
            refresh_token=refresh_token_hash,
            expired_at=datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
        )

        return {
            "access_token": tokens.access_token,
            "refresh_token": tokens.refresh_token,
            "token_type": "bearer",
            "expires_in": expires_at,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )




# --------------------------------------------------
# API 2: Refresh Token
# --------------------------------------------------

@app.post("/api/auth/refresh",response_model=TokenResponse,)
def refresh_token(
    request: RefreshRequest,
):
    try:
        incoming_hash = hash_refresh_token(request.refresh_token)
        print(f"Incoming Refresh Token Hash: {incoming_hash}")
        user_session = get_session_by_refresh_token_hash(incoming_hash)

        print(f"Retrieved User Session: {user_session}")

        if not user_session:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token",
            )

        # Issue new tokens
        tokens = issue_tokens(user_session.username)
        new_refresh_token_hash = hash_refresh_token(tokens.refresh_token)

        print(f"New Refresh Token Hash: {new_refresh_token_hash}")

        # Update the session in the database with the new refresh token hash
        session_updated = update_session(
            username=user_session.username,
            access_token=tokens.access_token,
            refresh_token=new_refresh_token_hash,
            updated_at=datetime.now(timezone.utc),
            expired_at=datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
        )
        print(f"Session Updated: {session_updated}")

        return {
            "success": True,
            "message": "Token refreshed successfully",
            "access_token": tokens.access_token,
            "refresh_token": tokens.refresh_token,
            "expires_in": tokens.expires_in,
            "token_type": "bearer"
        }
    except HTTPException:
        raise

    except Exception as e:
        print(f"Refresh token error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Unable to refresh token"
        )


@app.post("/api/auth/logout")
def logout_api(
    request: LogoutRequest,
):
    try:
        username = request.username.lower()
        access_token = request.access_token

        session_info = get_session_by_access_token(username, access_token)
        if not session_info or session_info.username != username:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid session or user",
            )

        # Delete the session from the database
        delete_session(username=username, access_token=access_token)

        return {
            "success": True,
            "message": "Logged out successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"Logout error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Unable to logout"
        )





# --------------------------------------------------
# File Upload API
# --------------------------------------------------

@app.post("/api/upload")
async def upload_file(
    username: str = Form(..., description="Username of the uploader"),
    files: list[UploadFile] = File(..., description="Files to upload"),
):
    return {
        "username": username,
        "total_files": len(files),
        "filenames": [file.filename for file in files],
    }


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title=app.title,
        version=app.version,
        routes=app.routes,
    )

    # Convert the schema to a format Swagger UI recognizes
    for component in schema.get("components", {}).get("schemas", {}).values():
        for prop in component.get("properties", {}).values():
            targets = [prop]

            if prop.get("type") == "array":
                targets.append(prop.get("items", {}))

            for target in targets:
                if target.get("contentMediaType") == "application/octet-stream":
                    target.pop("contentMediaType", None)
                    target["format"] = "binary"

    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi


# --------------------------------------------------
# Optional: Protected API example
# --------------------------------------------------

@app.get("/api/protected")
def protected_api(
    credentials=__import__(
        "fastapi"
    ).Depends(bearer_scheme),
):
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing access token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "iat", "type"]},
        )

        if payload["type"] != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type",
            )

        return {
            "message": "Access granted",
            "username": payload["sub"],
        }

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )


@app.get("/")
def health_check():
    return {"message": "Authentication API is running"}




## Create a new user in the database (for testing purposes)
@app.post("/api/create_user")
def create_user_endpoint(
    username: str, 
    password: str
):
    try:
        password_hasher = PasswordHash.recommended()
        password_hash = password_hasher.hash(password)

        user = create_user(username, password_hash)
        return {"message": "User created successfully", "username": user.user_name}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )



if __name__ == "__main__":
    uvicorn.run(
        "main:app", 
        host=str(settings.app_host), 
        port=int(settings.app_port),
        reload=True
    )
