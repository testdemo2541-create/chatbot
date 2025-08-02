"""openai_django URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from base_app.views import *
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    # path('', query_view, name='query'),
    path('', chat_view, name='chat'),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('api/view-pdf/<int:file_id>/', view_pdf, name='view_pdf'),
    path('register/', register_view, name='register_view'),
    path('forgot_password/', forgot_password_view, name='forgot_password_view'),
    path('api/upload-pdf/', upload_pdf, name='upload_pdf'),
    path('api/delete-pdf/<int:pdf_id>/', delete_pdf, name='delete_pdf'),
    path('api/clear-conversation/', clear_conversation_view, name='clear_conversation'),
    path('api/list-pdfs/', list_pdfs, name='list_pdfs'),

]+ static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

