from django.shortcuts import render
from django.http import JsonResponse
from .oai_queries import get_completion

# def query_view(request):
#     if request.method == 'POST':
#         prompt = request.POST.get('prompt')
#         response = get_completion(prompt)
#         return JsonResponse({'response': response['answer']})
#     return render(request, 'query1.html')

def query_view(request):
    if request.method == 'POST':
        prompt = request.POST.get('prompt')
        response = get_completion(prompt)
        
        # Extract sources information
        sources = []
        if 'sources' in response and response['sources']:
            for source in response['sources']:
                metadata = source.get('metadata', {})
                source_info = {
                    'document_name': metadata.get('source', '').split('/')[-1],  # Extract filename
                    'page_number': metadata.get('page', ''),
                    'page_label': metadata.get('page_label', ''),
                    'content_preview': source.get('content', '')[:150] + '...' if len(source.get('content', '')) > 150 else source.get('content', '')
                }
                sources.append(source_info)
        
        return JsonResponse({
            'response': response['answer'],
            'sources': sources
        })
    return render(request, 'query10.html')
