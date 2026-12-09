
from db_connection import db_session


class SchemaInspector:

    def get_database_schema(self):

        schema_info = {}

        with db_session(dict_cursor=False) as cursor:

            # Get all tables
            cursor.execute("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                AND table_type = 'BASE TABLE'
            """)

            tables = cursor.fetchall()

            for (table_name,) in tables:

                # Get columns
                cursor.execute("""
                    SELECT
                        column_name,
                        data_type,
                        is_nullable
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                    AND table_name = %s
                    ORDER BY ordinal_position
                """, (table_name,))

                columns = cursor.fetchall()

                # Get primary keys
                cursor.execute("""
                    SELECT column_name
                    FROM information_schema.key_column_usage
                    WHERE table_schema = 'public'
                    AND table_name = %s
                    AND constraint_name IN (
                        SELECT constraint_name
                        FROM information_schema.table_constraints
                        WHERE table_schema = 'public'
                        AND table_name = %s
                        AND constraint_type = 'PRIMARY KEY'
                    )
                """, (table_name, table_name))

                primary_keys = [
                    row[0] for row in cursor.fetchall()
                ]

                # Get foreign keys
                cursor.execute("""
                    SELECT
                        kcu.column_name,
                        ccu.table_name AS referenced_table,
                        ccu.column_name AS referenced_column
                    FROM information_schema.key_column_usage kcu
                    JOIN information_schema.constraint_column_usage ccu
                        ON kcu.constraint_name = ccu.constraint_name
                        AND kcu.constraint_schema = ccu.constraint_schema
                    JOIN information_schema.table_constraints tc
                        ON tc.constraint_name = kcu.constraint_name
                        AND tc.constraint_schema = kcu.constraint_schema
                    WHERE tc.constraint_type = 'FOREIGN KEY'
                    AND kcu.table_schema = 'public'
                    AND kcu.table_name = %s
                """, (table_name,))

                foreign_keys = cursor.fetchall()

                schema_info[table_name] = {
                    "columns": [
                        {
                            "name": col[0],
                            "type": col[1],
                            "nullable": col[2] == "YES"
                        }
                        for col in columns
                    ],
                    "primary_keys": primary_keys,
                    "foreign_keys": [
                        {
                            "column": fk[0],
                            "references_table": fk[1],
                            "references_column": fk[2]
                        }
                        for fk in foreign_keys
                    ]
                }
        print(f"schema_info : \n{schema_info}\n")

        return schema_info
