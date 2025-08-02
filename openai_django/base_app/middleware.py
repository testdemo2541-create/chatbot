# Create a new file: middleware.py (in your app directory)

class PDFSecurityMiddleware:
    """
    Custom middleware to remove security headers for PDF views
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        
        # Check if this is a PDF view request
        if request.path.startswith('/api/view-pdf/'):
            # Remove or modify headers that prevent iframe display
            if 'X-Frame-Options' in response:
                response['X-Frame-Options'] = 'SAMEORIGIN'
            
            # Add headers to allow embedding
            response['Content-Security-Policy'] = "frame-ancestors 'self'"
            
            # Remove any COOP headers
            if 'Cross-Origin-Opener-Policy' in response:
                del response['Cross-Origin-Opener-Policy']
                
        return response

# Then add this middleware to your settings.py:
# MIDDLEWARE = [
#     'django.middleware.security.SecurityMiddleware',
#     'your_app.middleware.PDFSecurityMiddleware',  # Add this line
#     'django.contrib.sessions.middleware.SessionMiddleware',
#     # ... other middleware
# ]