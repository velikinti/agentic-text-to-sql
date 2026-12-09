
# import os
import json
# from dotenv import load_dotenv
from pathlib import Path

from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from settings import settings
# load_dotenv()


class QueryAnalyzer:

    def __init__(self):
        self.llm = ChatOllama(
            base_url=settings.ollama_url,
            model = settings.ollama_model_name,
            temperature = 0
        )

        prompt_path = (
            Path(__file__).resolve().parent.parent
            / "prompts"
            / "analyzer.txt"
        )

        self.system_prompt = prompt_path.read_text(
            encoding="utf-8"
        )

        self.prompt = ChatPromptTemplate.from_messages([
            ("system", self.system_prompt),
            ("human", "{user_query}")
        ])

        self.chain = self.prompt | self.llm


    def analyze(self, user_query: str) -> dict:
        response = self.chain.invoke({
            "user_query": user_query
        })

        try:
            return json.loads(response.content)

        except json.JSONDecodeError:
            raise ValueError(
                f"LLM returned invalid JSON: {response.content}"
            )
