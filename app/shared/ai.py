"""
AI Module

Azure OpenAI (Microsoft AI Foundry) integration via LangChain.
"""
from langchain_openai import AzureChatOpenAI
from .config import (
    AZURE_OPENAI_ENDPOINT,
    AZURE_OPENAI_API_KEY,
    AZURE_OPENAI_CHAT_DEPLOYMENT,
    AZURE_OPENAI_API_VERSION,
)


def get_chat_model(temperature: float = 0.0) -> AzureChatOpenAI:
    """
    Get Azure OpenAI Chat model for analysis tasks.
    
    Args:
        temperature: Sampling temperature (0.0 for deterministic output)
        
    Returns:
        AzureChatOpenAI instance configured with project settings
    """
    assert AZURE_OPENAI_ENDPOINT, "AZURE_OPENAI_ENDPOINT environment variable not set"
    assert AZURE_OPENAI_API_KEY, "AZURE_OPENAI_API_KEY environment variable not set"
    assert AZURE_OPENAI_CHAT_DEPLOYMENT, "AZURE_OPENAI_CHAT_DEPLOYMENT environment variable not set"
    assert AZURE_OPENAI_API_VERSION, "AZURE_OPENAI_API_VERSION environment variable not set"
    
    return AzureChatOpenAI(
        azure_deployment=AZURE_OPENAI_CHAT_DEPLOYMENT,
        azure_endpoint=AZURE_OPENAI_ENDPOINT,
        api_key=AZURE_OPENAI_API_KEY,
        api_version=AZURE_OPENAI_API_VERSION,
        temperature=temperature,
    )
