from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.contrib.sites.shortcuts import get_current_site
from django.core.mail import send_mail
from django.http import Http404, JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.contrib.auth.forms import PasswordResetForm
from django.db import IntegrityError
import json
import os
import pickle
from langchain.memory import ConversationBufferMemory
from langchain_huggingface import HuggingFaceEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_community.document_loaders import PyPDFLoader
from django.views.decorators.http import require_http_methods
from django.http import JsonResponse
from .chat import get_completion, clear_conversation
from .models import PDFDocument, Embedding

# Global conversation memory (you can also pass this as parameter)
conversation_memory = ConversationBufferMemory(return_messages=True)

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

def register_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        password1 = request.POST.get('password1')
        password2 = request.POST.get('password2')
        
        # Store form data for re-rendering on error
        form_data = {
            'username': username,
            'email': email,
            'first_name': first_name,
            'last_name': last_name,
        }
        
        # Validation
        if not all([username, email, first_name, last_name, password1, password2]):
            return render(request, 'register.html', {
                'error': 'All fields are required',
                'form_data': form_data
            })
        
        if password1 != password2:
            return render(request, 'register.html', {
                'error': 'Passwords do not match',
                'form_data': form_data
            })
        
        if len(password1) < 8:
            return render(request, 'register.html', {
                'error': 'Password must be at least 8 characters long',
                'form_data': form_data
            })
        
        if len(username) < 3:
            return render(request, 'register.html', {
                'error': 'Username must be at least 3 characters long',
                'form_data': form_data
            })
        
        # Check if username or email already exists
        if User.objects.filter(username=username).exists():
            return render(request, 'register.html', {
                'error': 'Username already exists',
                'form_data': form_data
            })
        
        if User.objects.filter(email=email).exists():
            return render(request, 'register.html', {
                'error': 'Email already registered',
                'form_data': form_data
            })
        
        try:
            # Create user
            user = User.objects.create_user(
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name,
                password=password1
            )
            
            return render(request, 'login.html', {
                'success': 'Account created successfully! You can now sign in.'
            })
            
        except IntegrityError:
            return render(request, 'register.html', {
                'error': 'Username or email already exists',
                'form_data': form_data
            })
        except Exception as e:
            return render(request, 'register.html', {
                'error': 'An error occurred while creating your account. Please try again.',
                'form_data': form_data
            })
    
    return render(request, 'register.html')

def forgot_password_view(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        
        if not email:
            return render(request, 'forgot_password.html', {'error': 'Email is required'})
        
        try:
            user = User.objects.get(email=email)
            
            # Generate password reset token
            token = default_token_generator.make_token(user)
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            
            # Build reset URL
            current_site = get_current_site(request)
            reset_url = f"http://{current_site.domain}/reset-password/{uid}/{token}/"
            
            # Send email
            subject = 'SSB Q&A Assistant - Password Reset Request'
            message = f"""
Hello {user.first_name},

You requested a password reset for your SSB Q&A Assistant account.

Click the link below to reset your password:
{reset_url}

This link will expire in 1 hour for security reasons.

If you didn't request this reset, please ignore this email.

Best regards,
SSB Q&A Assistant Team
            """
            
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [email],
                fail_silently=False,
            )
            
            return render(request, 'forgot_password.html', {'success': True})
            
        except User.DoesNotExist:
            # Don't reveal if email exists or not for security
            return render(request, 'forgot_password.html', {'success': True})
        except Exception as e:
            return render(request, 'forgot_password.html', {
                'error': 'An error occurred while sending the reset email. Please try again.'
            })
    
    return render(request, 'forgot_password.html')

def logout_view(request):
    logout(request)
    return redirect('login')

@login_required
def chat_view(request):
    if request.method == 'POST' and request.headers.get('Content-Type') == 'application/json':
        # Handle chat queries
        try:
            data = json.loads(request.body)
            prompt = data.get('prompt', '')
            
            if not prompt.strip():
                return JsonResponse({'error': 'Empty prompt'}, status=400)
            
            # Process chat query
            response = process_chat_query(prompt, request.user)
            
            return JsonResponse(response)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    
    # Get user's uploaded PDFs
    user_pdfs = PDFDocument.objects.filter(uploaded_by=request.user)
    return render(request, 'query14.html', {'user_pdfs': user_pdfs})

@login_required
@csrf_exempt
@require_http_methods(["POST"])
def clear_conversation_view(request):
    """Clear the conversation history"""
    try:
        # Clear the global conversation memory
        global conversation_memory
        success = clear_conversation(conversation_memory)
        
        if success:
            return JsonResponse({
                'success': True,
                'message': 'Conversation cleared successfully'
            })
        else:
            return JsonResponse({
                'success': False,
                'message': 'Failed to clear conversation'
            }, status=500)
            
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# PDF Management APIs
@login_required
@require_http_methods(["POST"])
def upload_pdf(request):
    # Check if user is staff/admin for upload permission
    if not request.user.is_staff:
        return JsonResponse({'error': 'Only authorized users can upload files'}, status=403)
    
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
    # Check if user is staff/admin for delete permission
    if not request.user.is_staff:
        return JsonResponse({'error': 'Only authorized users can delete files'}, status=403)
    
    try:
        pdf_document = PDFDocument.objects.get(id=pdf_id)
        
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
        pdfs = PDFDocument.objects.all().order_by('-uploaded_at')
        pdf_list = []
        
        for pdf in pdfs:
            pdf_list.append({
                'id': pdf.id,
                'name': pdf.name,
                'size': pdf.file_size,
                'uploaded_at': pdf.uploaded_at.isoformat(),
                'has_embedding': hasattr(pdf, 'embedding'),
                'uploaded_by': pdf.uploaded_by.username
            })
        
        return JsonResponse({'pdfs': pdf_list})
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
def view_pdf(request, file_id):
    try:
        pdf = PDFDocument.objects.get(id=file_id)
        
        # Check if file_path field has a file
        if not pdf.file_path:
            raise Http404("No file associated with this PDF document")
        
        # Get the actual file path from the FileField
        file_path = pdf.file_path.path
        
        # Check if file exists on disk
        if not os.path.exists(file_path):
            raise Http404("PDF file not found on disk")
        
        # Return PDF file for inline viewing
        with open(file_path, 'rb') as pdf_file:
            response = HttpResponse(pdf_file.read(), content_type='application/pdf')
            response['Content-Disposition'] = f'inline; filename="{pdf.name}"'
            response['Cache-Control'] = 'no-cache'
            return response
            
    except PDFDocument.DoesNotExist:
        raise Http404("PDF document not found in database")
    except Exception as e:
        # Log the error for debugging
        print(f"Error serving PDF {file_id}: {e}")
        raise Http404("Error serving PDF file")

# Alternative version if your PDFDocument model has a different structure
@login_required
def view_pdf_alternative(request, file_id):
    try:
        pdf = PDFDocument.objects.get(id=file_id)
        
        # Print model fields for debugging (remove this in production)
        print("PDFDocument fields:", [field.name for field in pdf._meta.fields])
        print("PDF object attributes:", dir(pdf))
        
        # Adjust this based on your actual model fields
        # Common field names to check:
        field_names_to_try = ['pdf_file', 'document', 'file_path', 'upload', 'pdf_document']
        
        file_path = None
        for field_name in field_names_to_try:
            if hasattr(pdf, field_name):
                field_value = getattr(pdf, field_name)
                if field_value:
                    if hasattr(field_value, 'path'):  # FileField/ImageField
                        file_path = field_value.path
                        break
                    elif isinstance(field_value, str):  # String path
                        file_path = field_value
                        break
        
        if not file_path:
            raise Http404("Could not determine file path")
        
        # Check if file exists
        if not os.path.exists(file_path):
            raise Http404(f"PDF file not found: {file_path}")
        
        # Return PDF file
        with open(file_path, 'rb') as pdf_file:
            response = HttpResponse(pdf_file.read(), content_type='application/pdf')
            response['Content-Disposition'] = f'inline; filename="{pdf.name}"'
            response['Cache-Control'] = 'no-cache'
            return response
            
    except PDFDocument.DoesNotExist:
        raise Http404("PDF not found")
    except Exception as e:
        print(f"Error in view_pdf: {e}")
        return HttpResponse(f"Error: {e}", status=500)


# @login_required
# def view_pdf(request, pdf_id):
#     try:
#         pdf_document = PDFDocument.objects.get(id=pdf_id)
        
#         # Serve the PDF file
#         response = HttpResponse(pdf_document.file_path.read(), content_type='application/pdf')
#         response['Content-Disposition'] = f'inline; filename="{pdf_document.name}"'
#         return response
        
#     except PDFDocument.DoesNotExist:
#         return JsonResponse({'error': 'PDF not found'}, status=404)
#     except Exception as e:
#         return JsonResponse({'error': str(e)}, status=500)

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
    """Process chat query against all uploaded documents"""
    try:
        # Get all embeddings (not just user's)
        all_pdfs = PDFDocument.objects.all()
        
        if not all_pdfs.exists():
            return {
                'response': 'No PDF documents are available. Please contact an administrator to upload documents.',
                'sources': []
            }
        
        all_results = []
        
        for pdf in all_pdfs:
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
                    print(f"Error loading embeddings for {pdf.name}: {str(e)}")
                    continue
        
        if not all_results:
            return {
                'response': 'No relevant information found in the available documents.',
                'sources': []
            }
        
        # Sort by relevance score (lower score = more similar)
        all_results.sort(key=lambda x: x['score'])
        
        # Generate response using the most relevant documents
        context = "\n\n".join([result['content'] for result in all_results[:5]])
        
        # Create a context-aware prompt for your LLM
        enhanced_prompt = f"""Context:{context}Question: {prompt}"""
        
        # Get completion with context
        try:
            response = get_completion(enhanced_prompt,memory=conversation_memory)
            
            # Handle different response formats from get_completion
            if isinstance(response, dict):
                ai_response = response.get('answer', response.get('response', str(response)))
            else:
                ai_response = str(response)
                
                
        except Exception as e:
            print(f"Error getting completion: {str(e)}")
            ai_response = "I'm sorry, I encountered an error while processing your request. Please try again."
        
        # Prepare sources
        sources = []
        for result in all_results[:3]:  # Top 3 most relevant sources
            sources.append({
                'document_name': result['document_name'],
                'page_number': result['page_number']+1,
                'content_preview': result['content'][:200] + "..." if len(result['content']) > 200 else result['content']
            })
        
        return {
            'response': ai_response,
            'sources': sources
        }
        
    except Exception as e:
        print(f"Error in process_chat_query: {str(e)}")
        return {
            'response': f'Error processing query: {str(e)}',
            'sources': []
        }