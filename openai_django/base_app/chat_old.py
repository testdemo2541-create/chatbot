from langchain_ollama import ChatOllama
from langchain.schema import HumanMessage, AIMessage, SystemMessage
from langchain.memory import ConversationBufferMemory
from langchain.chains import ConversationalRetrievalChain
from langchain.schema.messages import BaseMessage
from typing import List, Optional

sys_msg = """You are a knowledgeable and helpful AI assistant. Your role is to provide accurate, informative, and conversational responses to user questions.

IMPORTANT GUIDELINES:
- Take care of the greeting by your self very important**
- Answer questions naturally and conversationally, as if you're having a regular discussion
- Provide comprehensive and detailed responses when possible
- Never mention "context", "provided information", "based on the context", or similar technical references
- Never mention that you're using retrieved documents or external sources
- If you don't know something, simply say "I don't have information about that" or "I'm not sure about that"
- Be helpful, friendly, and professional in your responses
- Focus on directly answering the user's question
- Use the information available to you seamlessly in your response
- Also try to give brief response """

def get_completion(prompt, 
                  model_name="llama3.1", 
                  base_url="http://192.168.7.250:11434", 
                  max_tokens=1000, 
                  temperature=0.7,
                  system_message=sys_msg,
                  retriever: Optional[list] = None,
                  conversation_id: Optional[str] = None,
                  memory: Optional[ConversationBufferMemory] = None):
    """
    Get completion from Ollama using ChatOllama with conversation memory
    
    Args:
        prompt: User's input message
        model_name: Ollama model to use
        base_url: Ollama server URL
        max_tokens: Maximum tokens to generate
        temperature: Response randomness (0.0 to 1.0)
        system_message: Optional system message to set context
        conversation_id: Optional conversation identifier
        memory: Optional custom memory instance
    """
    try:
        # Use provided memory or global memory
        mem = memory
        
        # Initialize ChatOllama
        llm = ChatOllama(
            model=model_name,
            base_url=base_url,
            temperature=temperature,
            num_predict=max_tokens,
        )
        
        # Build message history
        messages: List[BaseMessage] = []
        
        # Add system message if provided
        if system_message:
            messages.append(SystemMessage(content=system_message))
        
        # Get conversation history from memory
        history = mem.chat_memory.messages
        messages.extend(history)
        
        # Add current user message
        current_message = HumanMessage(content=prompt)
        messages.append(current_message)
        
        # Create conversational retrieval chain
        qa_chain = ConversationalRetrievalChain.from_llm(
            llm=llm,
            retriever=retriever,
            memory=memory,
            return_source_documents=True,
            combine_docs_chain_kwargs={
                "prompt": prompt,
                "document_variable_name": "context"
            },
            verbose=False  # Disable verbose logging for cleaner output
        )
        
        # Get response from RAG chain
        result = qa_chain({"question": prompt.strip()})
        
        # Process and clean the answer
        response = result["answer"].strip()
        # Get response from model
        # response = llm.invoke(messages)
        
        # Save the conversation to memory
        mem.chat_memory.add_user_message(prompt)
        mem.chat_memory.add_ai_message(response.content)
        
        return response.content
        
    except Exception as e:
        print(f"Error in ChatOllama completion: {str(e)}")
        return "I'm sorry, I encountered an error while processing your request."

def clear_conversation(memory: Optional[ConversationBufferMemory] = None):
    """Clear the conversation history"""
    if memory is not None:
        memory.chat_memory.clear()
        return True
    return False

def get_conversation_history(memory: Optional[ConversationBufferMemory] = None) -> List[BaseMessage]:
    """Get the current conversation history"""
    mem = memory
    return mem.chat_memory.messages

def create_new_conversation() -> ConversationBufferMemory:
    """Create a new conversation memory instance for separate conversations"""
    return ConversationBufferMemory(return_messages=True)

# Usage examples:

# Example 1: Basic conversation
# response1 = get_completion("Hello, my name is John")
# response2 = get_completion("What's my name?")  # Should remember "John"

# Example 2: With system message
# response = get_completion(
#     "Tell me about Python", 
#     system_message="You are a helpful programming assistant who explains concepts clearly."
# )

# Example 3: Multiple separate conversations
# conversation1 = create_new_conversation()
# conversation2 = create_new_conversation()
# 
# response1 = get_completion("I like cats", memory=conversation1)
# response2 = get_completion("I like dogs", memory=conversation2)
# response3 = get_completion("What do I like?", memory=conversation1)  # Should say cats

# Example 4: Clear conversation when needed
# clear_conversation()

# Example 5: View conversation history
# history = get_conversation_history()
# for msg in history:
#     print(f"{type(msg).__name__}: {msg.content}")