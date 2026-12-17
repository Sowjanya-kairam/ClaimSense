"""
ClaimSense — Agentic Motor Insurance Claims Processor
Purpose: The ONLY file that talks to OpenAI. Every call returns (result, usage) so we can show
         the exact cost of processing each claim — a number every client asks for.

Three helpers:
  parse() -> structured output (a Pydantic object) using the Responses API
  write() -> free text (used for the customer letter)
  embed() -> embeddings for the policy-wording retrieval
"""

import base64
from functools import lru_cache
from pathlib import Path

import numpy as np
from openai import OpenAI
from pydantic import BaseModel

from app import config
from langsmith.wrappers import wrap_openai

@lru_cache(maxsize=1)
def client() -> OpenAI:
    """Return a cached OpenAI client."""
    return wrap_openai(OpenAI())


def _usage(step:str, model:str, input_token_count:int, output_token_count:int) -> dict:
    """Return a dict of usage for a single step."""
    price_in, price_out = config.PRICES_USD_PER_1M.get(model, (0.0, 0.0))  # default to 0 if model not found
    cost_usd =(input_token_count * price_in) + (output_token_count * price_out)
    return {
        "step": step,
        "model": model,
        "input_tokens": input_token_count,
        "output_tokens": output_token_count,
        "total_cost": cost_usd*config.USD_TO_INR,
    }

def pdf_part(path: Path) -> dict:
    """Return a base64-encoded string of the PDF file at the given path."""
    data =  base64.b64encode(path.read_bytes()).decode("utf-8")
    return {
        "type": "input_file",
        "file_data": f"data:application/pdf;base64,{data}",
        "filename": path.name,
    }

def text_part(text: str) -> dict:
    """Return a text part for the Responses API."""
    return {
        "type": "input_text",
        "text": text,
    }

def parse(step:str, instructions:str, content:list[dict],schema:type[BaseModel])->tuple[BaseModel, dict]:
    """Parse the content using the Responses API and return a Pydantic object and usage info."""
    model = config.OPENAI_MODEL
    response = client().responses.parse(
        model=model,
        instructions=instructions,
        input = [{"role": "user", "content": content}],
        text_format = schema,
        temperature = 0.0,
    )
    output_text = response.output_text
    output_dict = response.output_parsed
    usage = _usage(step, model, response.usage.input_tokens, response.usage.output_tokens)
    return response.output_parsed, usage

def write(step:str, instructions:str, text:str)->tuple[str, dict]:
    """Write the letter using the Responses API and return the result and usage info."""
    model = config.OPENAI_MODEL
    response = client().responses.create(
        model=model,
        instructions=instructions,
        input =  text,
        temperature = 0.3,
    )
    usage = _usage(step, model, response.usage.input_tokens, response.usage.output_tokens)
    return response.output_text.strip(), usage

def embed(step:str, text:list[str])->tuple[list[float], dict]:
    """Return the embedding of the text using the Embeddings API and usage info."""
    model = config.EMBEDDING_MODEL
    response = client().embeddings.create(
        model=model,
        input=text,
    )
    vectors = np.array([item.embedding for item in response.data],dtype=np.float32).tolist()
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    usage = _usage(step, model, response.usage.total_tokens, 0)
    return vectors, usage
