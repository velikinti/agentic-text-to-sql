from typing import TypedDict, Optional, List, Dict, Any

class TextToSQLState(TypedDict):
    # User input
    user_query: str

    # Query classification fields
    needs_clarification: bool
    clarification_question: Optional[str]
    clarification_response: Optional[str]
    clarification_count: int
    analysis: Optional[Dict[str, Any]]

    # Schema retrieval
    retrieved_schema: Dict[str, Any]
    database_schema: Dict[str, Any]

    # SQL generation and validation
    generated_sql: str
    validation_errors: List[str]
    is_valid: bool
    retry_count: int

    # HITL
    human_feedback: Optional[str]
    human_decision: Optional[Dict[str, Any]]
    approved: bool
    status: str

    # SQL execution
    execution_results: Optional[Dict[str, Any]]
    execution_status: Optional[str]
    execution_error: Optional[str]

    # Final response
    final_response: Optional[str]