from django.db import models
from django.contrib.auth.models import User
import os

class PDFDocument(models.Model):
    name = models.CharField(max_length=255)
    file_path = models.FileField(upload_to='pdfs/')
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    file_size = models.BigIntegerField()
    
    def __str__(self):
        return self.name

class Embedding(models.Model):
    pdf_document = models.OneToOneField(PDFDocument, on_delete=models.CASCADE, related_name='embedding')
    embedding_file_path = models.FileField(upload_to='embeddings/')
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Embedding for {self.pdf_document.name}"