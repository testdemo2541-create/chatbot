from langchain.chains import ConversationalRetrievalChain
from langchain.memory import ConversationBufferMemory
from langchain_ollama.chat_models import ChatOllama
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.prompts import PromptTemplate

class RAGAPI:
    def __init__(self, 
                 model_name="llama3.2-vision", 
                 base_url="192.168.7.250:11434",
                 embedding_model="sentence-transformers/all-MiniLM-L6-v2",
                 index_path="rag/faiss_index"):
        """Initialize RAG API with LLM and vector store"""
        
        # Initialize LLM
        self.llm = ChatOllama(
            model=model_name, 
            base_url=base_url, 
            temperature=0.3  # Slightly increased for more natural responses
        )
        
        # Initialize embeddings (same as used in indexing)
        self.embeddings = HuggingFaceEmbeddings(model_name=embedding_model)
        
        # Load the pre-built index
        self.vectorstore = self._load_index(index_path)
        
        # Initialize memory for conversation
        self.memory = ConversationBufferMemory(
            memory_key="chat_history",
            return_messages=True,
            output_key="answer"
        )
        
        # Create the RAG chain
        self.qa_chain = self._create_rag_chain()
    
    def _load_index(self, index_path):
        """Load the pre-built FAISS index"""
        try:
            vectorstore = FAISS.load_local(
                index_path, 
                self.embeddings,
                allow_dangerous_deserialization=True
            )
            print(f"Successfully loaded index from {index_path}")
            return vectorstore
        except Exception as e:
            print(f"Error loading index: {e}")
            raise Exception(f"Failed to load index: {e}")
    
    def _create_rag_chain(self):
        """Create the RAG chain with custom prompt"""
        
        # Enhanced system prompt for natural conversation
        custom_prompt = PromptTemplate(
            template="""You are a knowledgeable and helpful AI assistant. Your role is to provide accurate, informative, and conversational responses to user questions.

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
- Also try to give brief response

# Previous conversation:
# {chat_history}

# Relevant information:
# {context}

User's question: {question}

Your response:""",
            input_variables=["context", "chat_history", "question"]
        )
        
        # Create conversational retrieval chain
        qa_chain = ConversationalRetrievalChain.from_llm(
            llm=self.llm,
            retriever=self.vectorstore.as_retriever(
                search_kwargs={
                    "k": 5,  # Retrieve top 5 relevant chunks for better coverage
                    "fetch_k": 20  # Fetch more candidates before filtering
                }
            ),
            memory=self.memory,
            return_source_documents=True,
            combine_docs_chain_kwargs={
                "prompt": custom_prompt,
                "document_variable_name": "context"
            },
            verbose=False  # Disable verbose logging for cleaner output
        )
        
        return qa_chain
    
    def query(self, question):
        """
        Main API method to query the RAG system
        
        Args:
            question (str): User question
            
        Returns:
            dict: Response containing answer and sources
        """
        if not question or not question.strip():
            return {
                "success": False,
                "error": "Question cannot be empty",
                "answer": None,
                "sources": []
            }
        
        try:
            # Get response from RAG chain
            result = self.qa_chain({"question": question.strip()})
            
            # Process and clean the answer
            answer = result["answer"].strip()
            
            # Remove any remaining technical references that might slip through
            technical_phrases = [
                "based on the context provided",
                "according to the context",
                "from the provided context",
                "the context mentions",
                "based on the provided information",
                "according to the provided information",
                "the provided text states",
                "based on the available context"
            ]
            
            for phrase in technical_phrases:
                answer = answer.replace(phrase, "").strip()
                # Clean up any resulting double spaces or awkward sentence starts
                answer = " ".join(answer.split())
            
            # Always include sources
            sources = []
            for doc in result["source_documents"]:
                source_info = {
                    "content": doc.page_content,
                    "metadata": doc.metadata if hasattr(doc, 'metadata') else {}
                }
                sources.append(source_info)
            
            response = {
                "success": True,
                "answer": answer,
                "question": question.strip(),
                "sources": sources
            }
            
            return response
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "answer": f"I apologize, but I encountered an issue while processing your question. Please try again.",
                "sources": []
            }
    
    def clear_memory(self):
        """Clear conversation memory"""
        self.memory.clear()
        return {"success": True, "message": "Memory cleared"}
    
    def get_memory(self):
        """Get current conversation memory"""
        return {
            "success": True,
            "memory": str(self.memory.buffer)
        }
    
    def health_check(self):
        """Check if the RAG system is healthy"""
        try:
            if self.vectorstore is None:
                return {"status": "unhealthy", "error": "Vector store not loaded"}
            
            # Try a simple query
            test_result = self.query("test")
            
            return {
                "status": "healthy", 
                "vector_store_loaded": True,
                "llm_accessible": test_result["success"]
            }
        except Exception as e:
            return {"status": "unhealthy", "error": str(e)}

# Example usage for API integration
def create_rag_instance():
    """Factory function to create RAG instance"""
    try:
        rag_api = RAGAPI(
            model_name="llama3.2-vision",
            base_url="192.168.7.250:11434",
            embedding_model="sentence-transformers/all-MiniLM-L6-v2",
            index_path="faiss_index"
        )
        return rag_api
    except Exception as e:
        print(f"Error creating RAG instance: {e}")
        return None

# Example API usage
# if __name__ == "__main__":
#     # Initialize RAG API
#     rag_api = create_rag_instance()
    
#     if rag_api:
#         # Health check
#         health = rag_api.health_check()
#         print("Health check:", health)
        
#         # Example queries
#         response1 = rag_api.query("What is the main topic?")
#         print("Response 1:", response1)
        
#         response2 = rag_api.query("Tell me more about that")
#         print("Response 2:", response2)
        
#         # Get memory
#         memory = rag_api.get_memory()
#         print("Memory:", memory)
        
#         # Clear memory
#         clear_result = rag_api.clear_memory()
#         print("Clear memory:", clear_result)