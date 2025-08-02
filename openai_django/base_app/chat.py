from langchain_ollama import ChatOllama
from langchain.schema import HumanMessage, AIMessage, SystemMessage
from langchain.memory import ConversationBufferMemory
from langchain.chains import ConversationalRetrievalChain
from langchain.schema.messages import BaseMessage
from langchain.prompts import PromptTemplate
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
                  retriever=None,
                  conversation_id: Optional[str] = None,
                  memory: Optional[ConversationBufferMemory] = None):
    """
    Get completion from Ollama using ConversationalRetrievalChain with retriever
    """
    try:
        # Use provided memory or create new one
        if memory is None:
            memory = ConversationBufferMemory(
                memory_key="chat_history",
                return_messages=True,
                output_key="answer"
            )
        
        # Initialize ChatOllama
        llm = ChatOllama(
            model=model_name,
            base_url=base_url,
            temperature=temperature,
            num_predict=max_tokens,
        )
        
        # If no retriever provided, use direct LLM
        if retriever is None:
            # Build message history for direct LLM call
            messages: List[BaseMessage] = []
            
            # Add system message if provided
            if system_message:
                messages.append(SystemMessage(content=system_message))
            
            # Get conversation history from memory
            history = memory.chat_memory.messages
            messages.extend(history)
            
            # Add current user message
            current_message = HumanMessage(content=prompt)
            messages.append(current_message)
            
            # Get response from model
            response = llm.invoke(messages)
            
            # Save the conversation to memory
            memory.chat_memory.add_user_message(prompt)
            memory.chat_memory.add_ai_message(response.content)
            
            return response.content
        
        # Use retriever with manual conversation handling
        else:
            try:
                # Get relevant documents using retriever
                relevant_docs = retriever.get_relevant_documents(prompt)
                
                # Build context from retrieved documents
                context = "\n\n".join([doc.page_content for doc in relevant_docs[:5]])
                
                # Get conversation history
                history = memory.chat_memory.messages
                
                # Build enhanced prompt with context and history
                enhanced_prompt = f"""You are a knowledgeable and helpful AI assistant. Answer the user's question naturally and conversationally using the provided information. Don't mention that you're using external sources or context.

                                    IMPORTANT GUIDELINES:
                                    - Take care of the greeting by yourself very important**
                                    - Answer questions naturally and conversationally
                                    - Provide comprehensive and detailed responses when possible
                                    - Never mention "context", "provided information", "based on the context", or similar technical references
                                    - If you don't know something, simply say "I don't have information about that"
                                    - Be helpful, friendly, and professional in your responses
                                    - Also try to give brief response
                                    - Strict rule don't reply if you don't found relevent containt in provided documents.

                                    Relevant Information:
                                    {context}

                                    """
                
                # Add recent conversation history (last 4 messages to keep it manageable)
                recent_history = history[-4:] if len(history) > 4 else history
                if recent_history:
                    enhanced_prompt += "Recent Conversation:\n"
                    for msg in recent_history:
                        if isinstance(msg, HumanMessage):
                            enhanced_prompt += f"User: {msg.content}\n"
                        elif isinstance(msg, AIMessage):
                            enhanced_prompt += f"Assistant: {msg.content}\n"
                
                enhanced_prompt += f"\nUser: {prompt}\nAssistant:"
                
                # Get response using direct LLM call
                messages = [HumanMessage(content=enhanced_prompt)]
                response = llm.invoke(messages)
                
                # Save conversation to memory
                memory.chat_memory.add_user_message(prompt)
                memory.chat_memory.add_ai_message(response.content)
                
                # Clean up response
                cleaned_response = response.content.strip()
                
                # Remove any remaining technical references
                technical_phrases = [
                    "based on the context provided",
                    "according to the context",
                    "from the provided context",
                    "the context mentions",
                    "based on the provided information",
                    "according to the provided information",
                    "the provided text states",
                    "based on the available context",
                    "based on the relevant information"
                ]
                
                for phrase in technical_phrases:
                    cleaned_response = cleaned_response.replace(phrase, "").strip()
                    cleaned_response = " ".join(cleaned_response.split())
                
                return {
                    "answer": cleaned_response,
                    "source_documents": relevant_docs
                }
                
            except Exception as e:
                print(f"Error in retrieval approach: {str(e)}")
                # Fallback to direct LLM without context
                messages = [
                    SystemMessage(content=system_message),
                    HumanMessage(content=prompt)
                ]
                response = llm.invoke(messages)
                memory.chat_memory.add_user_message(prompt)
                memory.chat_memory.add_ai_message(response.content)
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
    if memory is not None:
        return memory.chat_memory.messages
    return []

def create_new_conversation() -> ConversationBufferMemory:
    """Create a new conversation memory instance for separate conversations"""
    return ConversationBufferMemory(
        memory_key="chat_history",
        return_messages=True,
        output_key="answer"
    )