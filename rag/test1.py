import os
from langchain.document_loaders import TextLoader, DirectoryLoader, PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.embeddings import HuggingFaceEmbeddings
from langchain.vectorstores import FAISS
import pickle

class RAGIndexer:
    def __init__(self, embedding_model="all-MiniLM-L6-v2"):
        """Initialize the RAG indexer with embedding model"""
        self.embeddings = HuggingFaceEmbeddings(model_name=embedding_model)
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
        )
        self.vectorstore = None
    
    def load_documents(self, data_path):
        """Load documents from a directory or single file"""
        documents = []
        
        if os.path.isfile(data_path):
            # Single file
            if data_path.endswith('.pdf'):
                loader = PyPDFLoader(data_path)
            else:
                loader = TextLoader(data_path, encoding='utf-8')
            documents.extend(loader.load())
        else:
            # Directory
            # Load text files
            text_loader = DirectoryLoader(
                data_path, 
                glob="**/*.txt", 
                loader_cls=TextLoader,
                loader_kwargs={'encoding': 'utf-8'}
            )
            documents.extend(text_loader.load())
            
            # Load PDF files
            pdf_loader = DirectoryLoader(
                data_path, 
                glob="**/*.pdf", 
                loader_cls=PyPDFLoader
            )
            documents.extend(pdf_loader.load())
        
        print(f"Loaded {len(documents)} documents")
        return documents
    
    def split_documents(self, documents):
        """Split documents into chunks"""
        texts = self.text_splitter.split_documents(documents)
        print(f"Split into {len(texts)} chunks")
        return texts
    
    def create_index(self, texts):
        """Create FAISS index from text chunks"""
        print("Creating embeddings and building index...")
        self.vectorstore = FAISS.from_documents(texts, self.embeddings)
        print("Index created successfully!")
        return self.vectorstore
    
    def save_index(self, index_path="faiss_index"):
        """Save the FAISS index to disk"""
        if self.vectorstore is None:
            raise ValueError("No index to save. Create index first.")
        
        self.vectorstore.save_local(index_path)
        print(f"Index saved to {index_path}")
    
    def build_complete_index(self, data_path, index_path="faiss_index"):
        """Complete indexing pipeline"""
        print("Starting RAG indexing pipeline...")
        
        # Load documents
        documents = self.load_documents(data_path)
        
        # Split documents
        texts = self.split_documents(documents)
        
        # Create index
        vectorstore = self.create_index(texts)
        
        # Save index
        self.save_index(index_path)
        
        print("Indexing complete!")
        return vectorstore

def main():
    # Initialize indexer
    indexer = RAGIndexer()
    
    # Specify your data directory or file path
    data_path = "documents/"  # Change this to your data directory
    index_path = "faiss_index"  # Where to save the index
    
    # Build the complete index
    try:
        vectorstore = indexer.build_complete_index(data_path, index_path)
        print("\n=== Indexing Summary ===")
        print(f"Data source: {data_path}")
        print(f"Index saved to: {index_path}")
        print(f"Vector store type: {type(vectorstore).__name__}")
    except Exception as e:
        print(f"Error during indexing: {e}")

if __name__ == "__main__":
    main()