from http.client import HTTPException

import jwt
import secrets
import hashlib
from typing import Dict
from threading import Lock
from datetime import datetime, timedelta, timezone
from db.crud.user_session_table import get_session_by_access_token
from schemas import TokenResponse
from langgraph.types import Command
from settings import settings


SECRET_KEY = settings.jwt_secret_key.get_secret_value()
if not SECRET_KEY:
    raise RuntimeError("Set the JWT_SECRET_KEY environment variable.")

ALGORITHM = settings.jwt_algorithm

ACCESS_TOKEN_EXPIRE_MINUTES = float(settings.access_token_expire_minutes)
REFRESH_TOKEN_EXPIRE_DAYS = float(settings.refresh_token_expire_days)

# In-memory refresh-token session store.
# Key: SHA-256 hash of refresh token.
# Value: username and expiration time.
refresh_sessions: Dict[str, dict] = {}
sessions_lock = Lock()

# --------------------------------------------------
# Token Utilities
# --------------------------------------------------

def create_access_token(username: str) -> str:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": username,
        "iat": now,
        "exp": expires_at,
        "type": "access",
    }

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_tokens(username: str) -> TokenResponse:
    access_token = create_access_token(username)
    refresh_token = generate_refresh_token()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def validate_access_token(access_token: str) -> str:
    try:
        payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        token_type = payload.get("type")

        if not username or token_type != "access":
            raise HTTPException(
                status_code=401,
                detail="Invalid access token"
            )

        # Check if the token is in the user_session table and not expired
        session_info = get_session_by_access_token(username, access_token)
        if not session_info:
            raise HTTPException(
                status_code=401,
                detail="Access token not found or expired"
            )
        return True
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Access token has expired"
        )






def handle_human_approval(graph, workflow_result, config):

    while "__interrupt__" in workflow_result:

        for item in workflow_result["__interrupt__"]:

            interrupt_data = item.value

            print("\n========== SQL REVIEW ==========")
            print("Generated SQL:")
            print(interrupt_data["generated_sql"])

            print("\nValidation Errors:")
            print(interrupt_data.get("validation_errors", []))

            print("\nAvailable Actions:")
            print("1. Approve")
            print("2. Edit")
            print("3. Reject")

            while True:

                action = input(
                    "\nEnter action [approve/edit/reject]: "
                ).strip().lower()

                if action in ["approve", "edit", "reject"]:
                    break

                print("Invalid action. Please try again.")

            if action == "approve":

                if not interrupt_data.get("is_valid"):
                    print("Cannot approve invalid SQL.")
                    continue

                decision = {
                    "action": "approve"
                }

            elif action == "edit":

                edited_sql = input(
                    "\nEnter edited SQL: "
                ).strip()

                if not edited_sql:
                    print("SQL cannot be empty.")
                    continue

                decision = {
                    "action": "edit",
                    "sql": edited_sql
                }

            elif action == "reject":

                feedback = input(
                    "\nEnter rejection feedback: "
                ).strip()

                if not feedback:
                    print("Feedback cannot be empty.")
                    continue

                decision = {
                    "action": "reject",
                    "feedback": feedback
                }

            workflow_result = graph.invoke(
                Command(resume=decision),
                config=config
            )

    return workflow_result
