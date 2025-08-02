from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import json
import os
import pickle
from langchain.embeddings import HuggingFaceEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.vectorstores import FAISS
from langchain.document_loaders import PyPDFLoader

from .oai_queries import get_completion
from .models import PDFDocument, Embedding

# Authentication Views
def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('chat')
        else:
            return render(request, 'login.html', {'error': 'Invalid credentials'})
    return render(request, 'login.html')

def logout_view(request):
    logout(request)
    return redirect('login')

# @login_required
# def chat_view(request):
#     if request.method == 'POST':
#         prompt = request.POST.get('prompt')
#         response = get_completion(prompt)
        
#         # Extract sources information
#         sources = []
#         if 'sources' in response and response['sources']:
#             for source in response['sources']:
#                 metadata = source.get('metadata', {})
#                 source_info = {
#                     'document_name': metadata.get('source', '').split('/')[-1],  # Extract filename
#                     'page_number': metadata.get('page', ''),
#                     'page_label': metadata.get('page_label', ''),
#                     'content_preview': source.get('content', '')[:150] + '...' if len(source.get('content', '')) > 150 else source.get('content', '')
#                 }
#                 sources.append(source_info)
        
#         return JsonResponse({
#             'response': response['answer'],
#             'sources': sources
#         })
#     # Get user's uploaded PDFs
#     user_pdfs = PDFDocument.objects.filter(uploaded_by=request.user)
#     return render(request, 'query11.html', {'user_pdfs': user_pdfs})


@login_required
def chat_view(request):
    if request.method == 'POST' and request.headers.get('Content-Type') == 'application/json':
        # Handle chat queries
        data = json.loads(request.body)
        prompt = data.get('prompt', '')
        
        # Your existing chat logic here
        response = process_chat_query(prompt, request.user)
        
        return JsonResponse(response)
    
    # Get user's uploaded PDFs
    user_pdfs = PDFDocument.objects.filter(uploaded_by=request.user)
    return render(request, 'query11.html', {'user_pdfs': user_pdfs})

# PDF Management APIs
@login_required
@require_http_methods(["POST"])
def upload_pdf(request):
    try:
        files = request.FILES.getlist('pdf_files')
        
        if not files:
            return JsonResponse({'error': 'No files provided'}, status=400)
        
        uploaded_files = []
        
        for file in files:
            # Check file size (250MB limit)
            if file.size > 250 * 1024 * 1024:
                return JsonResponse({'error': f'File {file.name} exceeds 250MB limit'}, status=400)
            
            # Check file type
            if not file.name.lower().endswith('.pdf'):
                return JsonResponse({'error': f'File {file.name} is not a PDF'}, status=400)
            
            # Create directories if they don't exist
            pdf_dir = os.path.join(settings.MEDIA_ROOT, 'pdfs')
            embedding_dir = os.path.join(settings.MEDIA_ROOT, 'embeddings')
            os.makedirs(pdf_dir, exist_ok=True)
            os.makedirs(embedding_dir, exist_ok=True)
            
            # Save PDF file
            file_name = file.name
            pdf_document = PDFDocument.objects.create(
                name=file_name,
                file_path=file,
                uploaded_by=request.user,
                file_size=file.size
            )
            
            # Generate embeddings
            try:
                embedding_file_path = generate_embeddings(pdf_document)
                
                # Create embedding record
                Embedding.objects.create(
                    pdf_document=pdf_document,
                    embedding_file_path=embedding_file_path
                )
                
                uploaded_files.append({
                    'id': pdf_document.id,
                    'name': pdf_document.name,
                    'size': pdf_document.file_size,
                    'uploaded_at': pdf_document.uploaded_at.isoformat()
                })
                
            except Exception as e:
                # If embedding generation fails, delete the PDF record
                pdf_document.delete()
                return JsonResponse({'error': f'Failed to generate embeddings for {file_name}: {str(e)}'}, status=500)
        
        return JsonResponse({
            'message': f'Successfully uploaded {len(uploaded_files)} files',
            'files': uploaded_files
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
@require_http_methods(["DELETE"])
def delete_pdf(request, pdf_id):
    try:
        pdf_document = PDFDocument.objects.get(id=pdf_id, uploaded_by=request.user)
        
        # Delete physical files
        if pdf_document.file_path:
            default_storage.delete(pdf_document.file_path.name)
        
        if hasattr(pdf_document, 'embedding') and pdf_document.embedding.embedding_file_path:
            default_storage.delete(pdf_document.embedding.embedding_file_path.name)
        
        # Delete database records (cascade will handle embedding)
        pdf_document.delete()
        
        return JsonResponse({'message': 'PDF deleted successfully'})
        
    except PDFDocument.DoesNotExist:
        return JsonResponse({'error': 'PDF not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
def list_pdfs(request):
    try:
        pdfs = PDFDocument.objects.filter(uploaded_by=request.user).order_by('-uploaded_at')
        pdf_list = []
        
        for pdf in pdfs:
            pdf_list.append({
                'id': pdf.id,
                'name': pdf.name,
                'size': pdf.file_size,
                'uploaded_at': pdf.uploaded_at.isoformat(),
                'has_embedding': hasattr(pdf, 'embedding')
            })
        
        return JsonResponse({'pdfs': pdf_list})
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

def generate_embeddings(pdf_document):
    """Generate embeddings for uploaded PDF"""
    try:
        # Load PDF
        loader = PyPDFLoader(pdf_document.file_path.path)
        documents = loader.load()
        
        # Split text
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )
        texts = text_splitter.split_documents(documents)
        
        # Create embeddings
        embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
        
        # Create FAISS vector store
        vectorstore = FAISS.from_documents(texts, embeddings)
        
        # Save embeddings
        embedding_filename = f"{os.path.splitext(pdf_document.name)[0]}.pkl"
        embedding_path = os.path.join('embeddings', embedding_filename)
        
        # Serialize and save the vectorstore
        with open(os.path.join(settings.MEDIA_ROOT, embedding_path), 'wb') as f:
            pickle.dump(vectorstore, f)
        
        return embedding_path
        
    except Exception as e:
        raise Exception(f"Failed to generate embeddings: {str(e)}")

def process_chat_query(prompt, user):
    """Process chat query against user's uploaded documents"""
    try:
        # Get user's embeddings
        user_pdfs = PDFDocument.objects.filter(uploaded_by=user)
        
        if not user_pdfs.exists():
            return {
                'response': 'Please upload some PDF documents first to get started.',
                'sources': []
            }
        
        all_results = []
        
        for pdf in user_pdfs:
            if hasattr(pdf, 'embedding'):
                try:
                    # Load embeddings
                    embedding_path = os.path.join(settings.MEDIA_ROOT, pdf.embedding.embedding_file_path.name)
                    with open(embedding_path, 'rb') as f:
                        vectorstore = pickle.load(f)
                    
                    # Search for relevant documents
                    results = vectorstore.similarity_search_with_score(prompt, k=3)
                    
                    for doc, score in results:
                        all_results.append({
                            'document_name': pdf.name,
                            'content': doc.page_content,
                            'page_number': doc.metadata.get('page', 'Unknown'),
                            'score': score
                        })
                        
                except Exception as e:
                    continue
        
        if not all_results:
            return {
                'response': 'No relevant information found in your documents.',
                'sources': []
            }
        
        # Sort by relevance score
        all_results.sort(key=lambda x: x['score'])
        
        # Generate response using the most relevant documents
        context = "\n\n".join([result['content'] for result in all_results[:5]])
        
        # Your LLM integration here
        response = get_completion(prompt)
        
        # Prepare sources
        sources = []
        for result in all_results[:3]:
            sources.append({
                'document_name': result['document_name'],
                'page_number': result['page_number'],
                'content_preview': result['content'][:200] + "..." if len(result['content']) > 200 else result['content']
            })
        
        return {
            'response': response,
            'sources': sources
        }
        
    except Exception as e:
        return {
            'response': f'Error processing query: {str(e)}',
            'sources': []
        }
