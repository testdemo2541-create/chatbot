# import settings
from django.conf import settings
from langchain.chains import ConversationChain
from langchain.memory import ConversationBufferMemory
from langchain_ollama.chat_models import ChatOllama
from .rag import RAGAPI
# from .models import 

# Initialize RAG API
rag_api = RAGAPI()

# LLM Model to generate response
def get_completion(prompt, api_url="http://192.168.7.250:11434", max_tokens=1000):
    """
    Get completion from custom LLM API
    """
    try:
        llm = ChatOllama()
        payload = {
            "prompt": prompt,
            "max_tokens": max_tokens,
            "temperature": 0.7
        }
        
        response = requests.post(
            api_url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            return result.get('response', result.get('text', str(result)))
        else:
            return "I'm sorry, the AI service is currently unavailable."
            
    except Exception as e:
        print(f"Error in custom API completion: {str(e)}")
        return "I'm sorry, I encountered an error while processing your request."

def get_completion_old(prompt):

    if rag_api:
        # Health check
        health = rag_api.health_check()
        print("Health check:", health)
        
        # Example queries
        response = rag_api.query(prompt)
        print("Response 1:", response)
        return response

        
        # Get memory
        # memory = rag_api.get_memory()
        # print("Memory:", memory)
        
        # # Clear memory
        # clear_result = rag_api.clear_memory()
        # print("Clear memory:", clear_result)