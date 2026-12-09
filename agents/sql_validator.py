
# app/agents/sql_validator.py

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.qualify import qualify


class SQLValidator:

    DANGEROUS_FUNCTIONS = {
        "pg_read_file",
        "pg_read_binary_file",
        "pg_ls_dir",
        "pg_sleep",
        "pg_terminate_backend",
        "pg_cancel_backend",
        "pg_advisory_lock",
        "setval",
        "lo_import",
        "dblink"
    }

    def _get_columns(self, table_metadata):

        columns = table_metadata.get("columns", [])

        # Support both string columns and dictionary columns
        return [
            col if isinstance(col, str) else col["name"]
            for col in columns
        ]

    def _build_schema(self, database_schema, retrieved_schema):

        relevant_tables = retrieved_schema.get(
            "relevant_tables", []
        )

        schema_map = {}
        allowed_tables = set()

        for table in relevant_tables:

            table_name = table["table_name"]
            actual_table = database_schema.get(table_name)

            if not actual_table:
                raise ValueError(
                    f"Table not found in database metadata: {table_name}"
                )

            columns = self._get_columns(actual_table)

            schema_map[table_name] = {
                col: "UNKNOWN" for col in columns
            }

            allowed_tables.add(table_name.lower())

        return schema_map, allowed_tables

    def validate(
        self,
        sql_query,
        retrieved_schema,
        database_schema
    ):

        errors = []

        try:
            # 1. Parse SQL
            statements = sqlglot.parse(
                sql_query,
                read="postgres"
            )

            if len(statements) != 1 or statements[0] is None:
                return {
                    "is_valid": False,
                    "errors": ["Only one SQL statement is allowed"],
                    "normalized_sql": None
                }

            parsed_sql = statements[0]

            # 2. Allow only SELECT / WITH SELECT queries
            if not isinstance(
                parsed_sql,
                (exp.Select, exp.Union, exp.Intersect, exp.Except)
            ):
                errors.append(
                    "Only SELECT queries are allowed"
                )

            # 3. Reject SELECT INTO
            if parsed_sql.find(exp.Into):
                errors.append(
                    "SELECT INTO is not allowed"
                )

            # 4. Reject locking queries
            if parsed_sql.find(exp.Lock):
                errors.append(
                    "SELECT FOR UPDATE/SHARE is not allowed"
                )

            # 5. Reject dangerous functions
            for func in parsed_sql.find_all(exp.Func):

                function_name = (
                    func.name or func.sql_name()
                ).lower()

                if function_name in self.DANGEROUS_FUNCTIONS:
                    errors.append(
                        f"Unsafe SQL function: {function_name}"
                    )

            # Stop before schema checks if SQL violates policy
            if errors:
                return {
                    "is_valid": False,
                    "errors": errors,
                    "normalized_sql": None
                }

            # 6. Validate tables and columns
            schema_map, allowed_tables = self._build_schema(
                database_schema,
                retrieved_schema
            )

            # Exclude CTE names from physical table checks
            cte_names = {
                cte.alias_or_name.lower()
                for cte in parsed_sql.find_all(exp.CTE)
            }

            for table in parsed_sql.find_all(exp.Table):

                table_name = table.name.lower()

                if table_name in cte_names:
                    continue

                if table_name not in allowed_tables:
                    errors.append(
                        f"Table not available in retrieved schema: "
                        f"{table.name}"
                    )

            if errors:
                return {
                    "is_valid": False,
                    "errors": errors,
                    "normalized_sql": None
                }

            # 7. Validate column references and aliases
            # SQLGlot resolves table aliases and column references.
            qualified_sql = qualify(
                parsed_sql.copy(),
                dialect="postgres",
                schema=schema_map,
                validate_qualify_columns=True,
                quote_identifiers=False
            )

            # 8. Return validated SQL
            return {
                "is_valid": True,
                "errors": [],
                "normalized_sql": qualified_sql.sql(
                    dialect="postgres"
                )
            }

        except Exception as exc:

            return {
                "is_valid": False,
                "errors": [str(exc)],
                "normalized_sql": None
            }
