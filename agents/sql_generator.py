
import json
from langchain_ollama import ChatOllama
from settings import settings

class SQLGenerator:

    def __init__(self):
        self.llm = ChatOllama(
            base_url=settings.ollama_url,
            model=settings.ollama_model_name,
            temperature=0.1
        )

    def generate_sql(self, user_query, retrieved_schema, validation_feedback=None):

        # Convert retrieved schema into readable JSON
        schema_context = json.dumps(
            retrieved_schema,
            indent=2
        )

        correction_instruction = ""

        if validation_feedback:
            correction_instruction = f"""
        PREVIOUS SQL VALIDATION FAILED.

        Validation errors:
        {validation_feedback}

        Regenerate the SQL query and fix all the errors.
        Do not repeat the previous mistakes.
        """

        prompt = f"""
You are an expert PostgreSQL SQL developer.

Your task is to generate a PostgreSQL SQL query
based on the user question and retrieved database schema.

USER QUESTION:
{user_query}

RETRIEVED SCHEMA:
{schema_context}

{correction_instruction}

INSTRUCTIONS:
1. Understand the user's question.
2. Identify the required tables and columns.
3. Use only tables and columns present in the retrieved schema.
4. Use the provided relationships for JOIN conditions.
5. Generate correct SQL syntax for PostgreSQL.
6. Apply WHERE conditions based on the user's question.
7. If the user requests top N records, use LIMIT N.
8. Never invent table names or column names.
9. Generate only SELECT queries.
10. Do not generate INSERT, UPDATE, DELETE, DROP or ALTER.
11. Return only the SQL query.
12. Do not include Markdown formatting or explanations.

SQL QUERY:
"""
        try:
            response = self.llm.invoke(prompt)
        except Exception as e:
            raise ValueError(f"SQL generation failed: {e}")

        sql_query = response.content.strip()

        # Remove Markdown code blocks if returned by LLM
        sql_query = sql_query.replace(
            "```sql", ""
        ).replace("```", "").strip()

        if not sql_query:
            raise ValueError("SQL generation failed: Empty response")

        return sql_query
