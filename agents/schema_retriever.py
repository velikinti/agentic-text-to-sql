import json
from pathlib import Path

from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from settings import settings
from db.schema_inspector import SchemaInspector


class SchemaRetriever:

    def __init__(self):

        self.llm = ChatOllama(
            base_url=settings.ollama_url,
            model=settings.ollama_model_name,
            temperature=0.1
        )

        prompt_path = (
            Path(__file__).resolve().parent.parent
            / "prompts"
            / "schema_retriever.txt"
        )

        self.system_prompt = prompt_path.read_text(
            encoding="utf-8"
        )

        self.prompt = ChatPromptTemplate.from_messages([
            ("system", self.system_prompt),
            ("human", "Retrieve the relevant database schema.")
        ])

        self.chain = self.prompt | self.llm

        self.inspector = SchemaInspector()

    def retrieve(self, user_query, query_analysis):

        print("Retrieving database schema...")

        database_schema = self.inspector.get_database_schema()

        response = self.chain.invoke({
            "user_query": user_query,
            "query_analysis": json.dumps(query_analysis),
            "database_schema": json.dumps(database_schema)
        })

        try:
            retrieved_schema = json.loads(response.content)

            # Verify that the LLM selected actual tables.
            available_tables = set(database_schema.keys())

            for table in retrieved_schema.get("relevant_tables", []):
                if table["table_name"] not in available_tables:
                    raise ValueError(
                        f"Unknown table selected: {table['table_name']}"
                    )

            return retrieved_schema, database_schema

        except json.JSONDecodeError:
            raise ValueError(
                f"Invalid schema retrieval response: {response.content}"
            )
