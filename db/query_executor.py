
# app/db/query_executor.py

from typing import Any, Dict
from db_connection import db_session

class SQLExecutor:

    def __init__(
        self,
        max_rows: int = 100,
        timeout_ms: int = 15000
    ):
        self.max_rows = max_rows
        self.timeout_ms = timeout_ms

    def execute(self, sql: str) -> Dict[str, Any]:

        try:
            with db_session(dict_cursor=False) as cursor:

                # Enforce read-only transaction
                cursor.execute(
                    "SET TRANSACTION READ ONLY"
                )

                # Configure query timeout
                cursor.execute(
                    f"SET LOCAL statement_timeout = {self.timeout_ms}"
                )

                # Execute approved SQL
                cursor.execute(sql)

                if cursor.description is None:
                    raise ValueError(
                        "SQL did not return a result set."
                    )

                columns = [
                    column[0]
                    for column in cursor.description
                ]

                # Fetch limited results
                rows = cursor.fetchmany(
                    self.max_rows + 1
                )

                truncated = len(rows) > self.max_rows

                rows = rows[:self.max_rows]

                # Convert tuples to dictionaries
                formatted_rows = [
                    dict(zip(columns, row))
                    for row in rows
                ]

                return {
                    "success": True,
                    "columns": columns,
                    "rows": formatted_rows,
                    "row_count": len(formatted_rows),
                    "truncated": truncated,
                    "error": None
                }

        except Exception as exc:

            return {
                "success": False,
                "columns": [],
                "rows": [],
                "row_count": 0,
                "truncated": False,
                "error": str(exc)
            }