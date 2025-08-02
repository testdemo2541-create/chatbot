from django.urls import path
from . import views

urlpatterns = [
    path('', views.chat_view, name='chat'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register_view, name='register_view'),
    path('api/view-pdf/<int:file_id>/', views.view_pdf, name='view_pdf'),
    path('forgot_password/', views.forgot_password_view, name='forgot_password_view'),
    path('api/upload-pdf/', views.upload_pdf, name='upload_pdf'),
    path('api/delete-pdf/<int:pdf_id>/', views.delete_pdf, name='delete_pdf'),
    path('api/clear-conversation/', views.clear_conversation_view, name='clear_conversation'),
    path('api/list-pdfs/', views.list_pdfs, name='list_pdfs'),
]