
# app/agents/response_generator.py

import json
from pathlib import Path

from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate
from settings import settings

class ResponseGenerator:

    def __init__(self, model_name="qwen2.5:3b"):

        self.llm = ChatOllama(
            base_url=settings.ollama_url,
            model=model_name,
            temperature=0.1
        )

        prompt_path = (
            Path(__file__).parent.parent
            / "prompts"
            / "response_generator.txt"
        )

        system_prompt = prompt_path.read_text(
            encoding="utf-8"
        )

        self.prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            (
                "human",
                """
                User Question:
                {user_query}

                Database Results:
                {execution_results}
                """
            )
        ])

        self.chain = self.prompt | self.llm

    def generate_response(
        self,
        user_query: str,
        execution_results: dict
    ) -> str:

        if not execution_results.get("success"):

            return (
                "I couldn't retrieve the requested information because the database query execution failed."
            )

        if not execution_results.get("rows"):

            return (
                "I couldn't find any records matching your request."
            )

        print(f"Response Generation Prompt : \n{self.prompt}")

        response = self.chain.invoke({
            "user_query": user_query,
            "execution_results": json.dumps(
                execution_results,
                default=str
            )
        })

        return response.content.strip()