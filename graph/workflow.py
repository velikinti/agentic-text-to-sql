
# app/graph/workflow.py

from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from langgraph.checkpoint.memory import MemorySaver

from db.query_executor import SQLExecutor
from agents.response_generator import ResponseGenerator

from graph.state import TextToSQLState

from agents.query_analyzer import QueryAnalyzer
from agents.schema_retriever import SchemaRetriever
from agents.sql_generator import SQLGenerator
from agents.sql_validator import SQLValidator


analyzer = QueryAnalyzer()
retriever = SchemaRetriever()
generator = SQLGenerator()
validator = SQLValidator()
sql_executor = SQLExecutor()
response_generator = ResponseGenerator()

MAX_RETRIES = 3



def query_analyzer_node(state):

    analysis = analyzer.analyze(
        user_query=state["user_query"]
    )

    return {
        "analysis": analysis,
        "needs_clarification": analysis.get(
            "needs_clarification", False
        ),
        "clarification_question": analysis.get(
            "clarification_question"
        )
    }

def schema_retriever_node(state):
    print("\n========================== SCHEMA RETRIEVER ==========================")
    print(f'User query : {state["user_query"]}')
    print(f"Query analysis : {state["analysis"]}")

    retrieved_schema, database_schema = retriever.retrieve(
        state["user_query"],
        state["analysis"]
    )
    print(f"retrieved_schema : \n{retrieved_schema}\n")
    print(f"database_schema : \n{database_schema}\n")
    print("===========================================================\n")

    return {
        "retrieved_schema": retrieved_schema,
        "database_schema": database_schema
    }

def sql_generator_node(state):

    generated_sql = generator.generate_sql(
        state["user_query"],
        state["retrieved_schema"],
        state["database_schema"]
    )

    return {
        "generated_sql": generated_sql,
        "status": "sql_generated"
    }


def ask_clarification_node(state):

    question = state["clarification_question"]

    # Pause workflow and wait for user response
    user_response = interrupt({
        "type": "clarification",
        "question": question,
        "original_query": state["user_query"]
    })

    # Append user's clarification to original query
    updated_query = (
        f"{state['user_query']}\n"
        f"Additional information: {user_response}"
    )

    return {
        "user_query": updated_query,
        "clarification_response": user_response,
        "clarification_count": (
            state.get("clarification_count", 0) + 1
        ),
        "needs_clarification": False,
        "clarification_question": None
    }



def route_after_analysis(state):

    if state["needs_clarification"]:

        if state.get("clarification_count", 0) >= 3:
            return "clarification_limit"

        return "ask_clarification"

    return "schema_retriever"



def sql_executor_node(state):

    result = sql_executor.execute(
        state["generated_sql"]
    )

    return {
        "execution_results": result,
        "execution_status": (
            "success" if result["success"] else "failed"
        ),
        "execution_error": result["error"]
    }

def response_generator_node(state):

    response = response_generator.generate_response(
        user_query=state["user_query"],
        execution_results=state["execution_results"]
    )

    return {
        "final_response": response
    }


def build_validation_workflow():

    workflow = StateGraph(TextToSQLState)

    # ---------------------------------
    # Node 1: Validate generated SQL
    # ---------------------------------
    def validate_sql(state):

        result = validator.validate(
            sql_query=state["generated_sql"],
            retrieved_schema=state["retrieved_schema"],
            database_schema=state["database_schema"]
        )

        return {
            "generated_sql": (
                result["normalized_sql"]
                if result["is_valid"]
                else state["generated_sql"]
            ),
            "is_valid": result["is_valid"],
            "validation_errors": result["errors"],
            "approved": False,
            "status": (
                "validated"
                if result["is_valid"]
                else "validation_failed"
            )
        }

    # ---------------------------------
    # Node 2: Regenerate invalid SQL
    # ---------------------------------
    def regenerate_sql(state):

        feedback = state.get("validation_errors", [])

        human_feedback = state.get("human_feedback")

        if human_feedback:
            feedback.append(
                f"Human feedback: {human_feedback}"
            )

        new_sql = generator.generate_sql(
            user_query=state["user_query"],
            retrieved_schema=state["retrieved_schema"],
            validation_feedback="\n".join(feedback)
        )

        return {
            "generated_sql": new_sql,
            "retry_count": state["retry_count"] + 1,
            "human_feedback": None,
            "status": "regenerating"
        }

    # ---------------------------------
    # Node 3: Human approval
    # ---------------------------------
    def human_review(state):

        decision = interrupt({
            "message": "SQL requires human review",
            "generated_sql": state["generated_sql"],
            "is_valid": state["is_valid"],
            "validation_errors": state["validation_errors"],
            "retry_count": state["retry_count"],
            "allowed_actions": (
                ["approve", "edit", "reject"]
                if state["is_valid"]
                else ["edit"]
            )
        })

        return {
            "human_decision": decision
        }

    # ---------------------------------
    # Node 4: Process human decision
    # ---------------------------------
    def process_human_decision(state):

        decision = state.get("human_decision") or {}

        action = decision.get("action")

        if action == "approve":

            if not state["is_valid"]:
                return {
                    "approved": False,
                    "status": "approval_blocked"
                }

            return {
                "approved": True,
                "status": "approved"
            }

        elif action == "edit":

            edited_sql = decision.get("sql", "").strip()

            if not edited_sql:
                return {
                    "approved": False,
                    "status": "invalid_human_edit"
                }

            return {
                "generated_sql": edited_sql,
                "approved": False,
                "human_feedback": None,
                "status": "human_edited"
            }

        elif action == "reject":

            if state["retry_count"] >= MAX_RETRIES:
                return {
                    "approved": False,
                    "status": "retry_limit_reached"
                }

            return {
                "approved": False,
                "human_feedback": decision.get(
                    "feedback", "Human rejected the SQL"
                ),
                "validation_errors": [
                    "Human rejected the generated SQL"
                ],
                "status": "human_rejected"
            }

        return {
            "approved": False,
            "status": "cancelled"
        }

    # ---------------------------------
    # Routing functions
    # ---------------------------------
    def route_validation(state):

        if state["is_valid"]:
            return "human_review"

        if state["retry_count"] < MAX_RETRIES:
            return "regenerate"

        return "human_review"

    def route_human_decision(state):

        decision = state.get("human_decision") or {}

        action = decision.get("action")

        if action == "approve" and state["approved"]:
            return "execute"

        if action == "edit" and state["status"] == "human_edited":
            return "validate"

        if (
            action == "reject"
            and state["retry_count"] < MAX_RETRIES
        ):
            return "regenerate"

        return END


    # Register nodes
    workflow.add_node("query_analyzer", query_analyzer_node)
    workflow.add_node("ask_clarification", ask_clarification_node)
    workflow.add_node("schema_retriever", schema_retriever_node)
    workflow.add_node("sql_generator", sql_generator_node)

    workflow.add_node("validate_sql", validate_sql)
    workflow.add_node("regenerate_sql", regenerate_sql)
    workflow.add_node("human_review", human_review)
    workflow.add_node(
        "process_human_decision",
        process_human_decision
    )
    workflow.add_node("sql_executor", sql_executor_node)
    workflow.add_node("response_generator", response_generator_node)


    # Register edges
    workflow.add_edge(START, "query_analyzer")
    workflow.add_conditional_edges(
        "query_analyzer",
        route_after_analysis,
        {
            "ask_clarification": "ask_clarification",
            "schema_retriever": "schema_retriever",
            "clarification_limit": END
        }
    )
    workflow.add_edge("ask_clarification", "query_analyzer")
    workflow.add_edge("schema_retriever", "sql_generator")

    workflow.add_edge("sql_generator", "validate_sql")

    workflow.add_conditional_edges(
        "validate_sql",
        route_validation,
        {
            "human_review": "human_review",
            "regenerate": "regenerate_sql"
        }
    )

    workflow.add_edge("regenerate_sql", "validate_sql")

    workflow.add_edge("human_review", "process_human_decision")

    workflow.add_conditional_edges(
        "process_human_decision",
        route_human_decision,
        {
            "validate": "validate_sql",
            "regenerate": "regenerate_sql",
            "execute": "sql_executor",
            END: END
        }
    )

    workflow.add_edge("sql_executor", "response_generator")

    workflow.add_edge("response_generator", END)

    # Checkpointer is required for HITL pause/resume
    memory = MemorySaver()

    return workflow.compile(
        checkpointer=memory
    )
