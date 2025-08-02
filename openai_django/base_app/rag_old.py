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
            temperature=0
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
        
        # Custom prompt template
        custom_prompt = PromptTemplate(
            template="""You are an AI assistant that answers questions based on the provided context. 
Use the following pieces of context to answer the question. If you don't know the answer based on the context, just say that you don't know.

Context: {context}

Chat History: {chat_history}

Question: {question}

Answer: """,
            input_variables=["context", "chat_history", "question"]
        )
        
        # Create conversational retrieval chain
        qa_chain = ConversationalRetrievalChain.from_llm(
            llm=self.llm,
            retriever=self.vectorstore.as_retriever(
                search_kwargs={"k": 4}  # Retrieve top 4 relevant chunks
            ),
            memory=self.memory,
            return_source_documents=True,
            combine_docs_chain_kwargs={"prompt": custom_prompt}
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
                "answer": result["answer"],
                "question": question.strip(),
                "sources": sources
            }
            
            return response
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "answer": None,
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