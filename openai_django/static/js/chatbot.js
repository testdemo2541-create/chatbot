$(document).ready(function() {
            let isLoading = false;
            let isUploading = false;
            // const isAdmin = {{ user.is_staff|yesno:"true,false" }} || {{ user.is_superuser|yesno:"true,false" }};
            const isAdmin = user.is_staff || user.is_superuser;

            // Load existing files
            loadFilesList();

            // Clear conversation functionality
            $('#clear-chat-btn').click(function() {
                if (!confirm('Are you sure you want to clear the conversation history? This action cannot be undone.')) {
                    return;
                }
                
                const button = $(this);
                const originalText = button.find('span').length ? button.find('span').text() : 'Clear Chat';
                
                // Disable button and show loading state
                button.prop('disabled', true);
                button.html(`
                    <div class="typing-indicator" style="transform: scale(0.7);">
                        <div class="typing-dot"></div>
                        <div class="typing-dot"></div>
                        <div class="typing-dot"></div>
                    </div>
                    Clearing...
                `);
                
                // Get CSRF token
                var csrftoken = Cookies.get('csrftoken');
                
                $.ajax({
                    url: '/api/clear-conversation/',
                    type: 'POST',
                    headers: { 'X-CSRFToken': csrftoken },
                    success: function(data) {
                        if (data.success) {
                            // Clear the chat messages
                            $('#response').empty();
                            
                            // Show welcome message again
                            showWelcomeMessage();
                            
                            // Show success notification
                            showNotification('Conversation cleared successfully!', 'success');
                        } else {
                            showNotification(data.message || 'Failed to clear conversation', 'error');
                        }
                    },
                    error: function(xhr) {
                        try {
                            const response = JSON.parse(xhr.responseText);
                            showNotification(response.error || 'Failed to clear conversation', 'error');
                        } catch (e) {
                            showNotification('Failed to clear conversation', 'error');
                        }
                    },
                    complete: function() {
                        // Re-enable button and restore original text
                        button.prop('disabled', false);
                        button.html(`
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <polyline points="3,6 5,6 21,6"></polyline>
                                <path d="m19,6v14a2,2 0 0,1 -2,2H7a2,2 0 0,1 -2,-2V6m3,0V4a2,2 0 0,1 2,-2h4a2,2 0 0,1 2,2v2"></path>
                                <line x1="10" y1="11" x2="10" y2="17"></line>
                                <line x1="14" y1="11" x2="14" y2="17"></line>
                            </svg>
                            Clear Chat
                        `);
                    }
                });
            });

            // Show welcome message when container is empty
            function showWelcomeMessage() {
                if ($('#response .message').length === 0) {
                    $('#response').append(`
                        <div class="welcome-message">
                            <img src="{% static 'Sashastra_Seema_Bal.png' %}" alt="SSB Logo" class="welcome-logo">
                            Welcome to SSB Q&A Assistant!<br>
                            ${isAdmin ? 'Upload your study materials and start asking questions.' : 'Browse available documents and start asking questions.'}
                        </div>
                    `);
                }
            }

            // Initialize welcome message
            showWelcomeMessage();

            // File upload functionality (only for admin users)
            if (isAdmin) {
                $('#upload-btn, #upload-area').click(function(e) {
                    if (e.target !== $('#file-input')[0]) {
                        $('#file-input').click();
                    }
                });

                $('#file-input').change(function() {
                    handleFileUpload(this.files);
                });

                // Drag and drop functionality (only for admin)
                let dragCounter = 0;

                $(document).on('dragenter', function(e) {
                    e.preventDefault();
                    if (isAdmin) {
                        dragCounter++;
                        $('#drag-overlay').addClass('active admin-only');
                    }
                });

                $(document).on('dragleave', function(e) {
                    e.preventDefault();
                    if (isAdmin) {
                        dragCounter--;
                        if (dragCounter === 0) {
                            $('#drag-overlay').removeClass('active admin-only');
                        }
                    }
                });

                $(document).on('dragover', function(e) {
                    e.preventDefault();
                });

                $(document).on('drop', function(e) {
                    e.preventDefault();
                    if (isAdmin) {
                        dragCounter = 0;
                        $('#drag-overlay').removeClass('active admin-only');
                        
                        const files = e.originalEvent.dataTransfer.files;
                        const pdfFiles = Array.from(files).filter(file => file.type === 'application/pdf');
                        
                        if (pdfFiles.length > 0) {
                            handleFileUpload(pdfFiles);
                        } else {
                            showNotification('Please upload only PDF files', 'error');
                        }
                    }
                });
            }

            function handleFileUpload(files) {
                if (isUploading || !isAdmin) return;
                
                const formData = new FormData();
                let totalSize = 0;
                
                for (let file of files) {
                    if (file.size > 250 * 1024 * 1024) {
                        showNotification(`File ${file.name} exceeds 250MB limit`, 'error');
                        return;
                    }
                    totalSize += file.size;
                    formData.append('pdf_files', file);
                }

                isUploading = true;
                $('#upload-btn').prop('disabled', true).text('Uploading...');
                $('#upload-progress').show();

                // Get CSRF token
                var csrftoken = Cookies.get('csrftoken');

                $.ajax({
                    url: '/api/upload-pdf/',
                    type: 'POST',
                    data: formData,
                    processData: false,
                    contentType: false,
                    headers: { 'X-CSRFToken': csrftoken },
                    xhr: function() {
                        var xhr = new window.XMLHttpRequest();
                        xhr.upload.addEventListener("progress", function(evt) {
                            if (evt.lengthComputable) {
                                var percentComplete = (evt.loaded / evt.total) * 100;
                                $('#progress-fill').css('width', percentComplete + '%');
                                $('#progress-text').text(`Uploading... ${Math.round(percentComplete)}%`);
                            }
                        }, false);
                        return xhr;
                    },
                    success: function(data) {
                        showNotification(data.message, 'success');
                        loadFilesList();
                        $('#file-input').val('');
                    },
                    error: function(xhr) {
                        const response = JSON.parse(xhr.responseText);
                        console.log(response.error, ">>>>")
                        showNotification(response.error || 'Upload failed', 'error');
                    },
                    complete: function() {
                        isUploading = false;
                        $('#upload-btn').prop('disabled', false).text('Select Files');
                        $('#upload-progress').hide();
                        $('#progress-fill').css('width', '0%');
                    }
                });
            }

            function loadFilesList() {
                $.ajax({
                    url: '/api/list-pdfs/',
                    type: 'GET',
                    success: function(data) {
                        const filesList = $('#files-list');
                        filesList.empty();
                        
                        if (data.pdfs.length === 0) {
                            filesList.append('<div class="empty-files">No documents uploaded yet</div>');
                        } else {
                            data.pdfs.forEach(function(pdf) {
                                const uploadDate = new Date(pdf.uploaded_at).toLocaleDateString();
                                const fileSize = formatFileSize(pdf.file_size || 0);
                                
                                filesList.append(`
                                    <div class="file-item" data-id="${pdf.id}" onclick="viewPDF(${pdf.id}, '${escapeHtml(pdf.name)}')">
                                        <div class="file-name">${escapeHtml(pdf.name)}</div>
                                        <div class="file-info">
                                            <span>Uploaded: ${uploadDate}</span>
                                            <span class="file-size">${fileSize}</span>
                                        </div>
                                        ${isAdmin ? `<button class="delete-btn ${isAdmin ? 'show' : ''}" onclick="event.stopPropagation(); deleteFile(${pdf.id})" title="Delete file">×</button>` : ''}
                                    </div>
                                `);
                            });
                        }
                    },
                    error: function() {
                        showNotification('Failed to load files list', 'error');
                    }
                });
            }

            // PDF viewing function
            window.viewPDF = function(fileId, fileName) {
                // Option 1: Open in new window/tab
                const pdfUrl = `/api/view-pdf/${fileId}/`;
                window.open(pdfUrl, '_blank', 'width=900,height=700,scrollbars=yes,resizable=yes');
            };

            // Close PDF modal - enhanced version
            $('#pdfClose').click(function() {
                closePDFModal();
            });

            // Close when clicking outside modal
            $('#pdfModal').click(function(e) {
                if (e.target === this) {
                    closePDFModal();
                }
            });

            // Close on Escape key
            $(document).keydown(function(e) {
                if (e.keyCode === 27 && $('#pdfModal').is(':visible')) {
                    closePDFModal();
                }
            });

            function closePDFModal() {
                $('#pdfModal').hide();
                $('#pdfFrame').attr('src', '');
                $('#pdfLoading').show();
                $('#pdfFrame').hide();
                // Remove any error messages
                $('#pdfModal .pdf-viewer > div').not('.pdf-loading, iframe').remove();
            }

            // Make deleteFile function global (only for admin)
            if (isAdmin) {
                window.deleteFile = function(fileId) {
                    if (!confirm('Are you sure you want to delete this file?')) return;

                    var csrftoken = Cookies.get('csrftoken');
                    
                    $.ajax({
                        url: `/api/delete-pdf/${fileId}/`,
                        type: 'DELETE',
                        headers: { 'X-CSRFToken': csrftoken },
                        success: function(data) {
                            showNotification(data.message, 'success');
                            loadFilesList();
                        },
                        error: function(xhr) {
                            const response = JSON.parse(xhr.responseText);
                            showNotification(response.error || 'Delete failed', 'error');
                        }
                    });
                };
            }

            function formatFileSize(bytes) {
                if (bytes === 0 || isNaN(bytes)) return '0 Bytes';
                const k = 1024;
                const sizes = ['Bytes', 'KB', 'MB', 'GB'];
                const i = Math.floor(Math.log(bytes) / Math.log(k));
                return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
            }

            function showNotification(message, type) {
                const notification = $(`
                    <div class="notification ${type}">
                        ${escapeHtml(message)}
                    </div>
                `);
                
                $('body').append(notification);
                
                setTimeout(function() {
                    notification.fadeOut(300, function() {
                        notification.remove();
                    });
                }, 3000);
            }

            // Auto-resize textarea
            $('#prompt').on('input', function() {
                this.style.height = 'auto';
                this.style.height = (this.scrollHeight) + 'px';
            });

            // Send message on Enter (without Shift)
            $('#prompt').keypress(function(event) {
                if (event.keyCode === 13 && !event.shiftKey) {
                    event.preventDefault();
                    if (!isLoading) {
                        $('#chat-form').submit();
                    }
                }
            });

            // Handle form submission
            $('#chat-form').on('submit', function(event) {
                event.preventDefault();
                
                if (isLoading) return;

                var prompt = $('#prompt').val().trim();
                if (!prompt) return;

                var dateTime = new Date();
                var time = dateTime.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});

                // Remove welcome message if present
                $('.welcome-message').remove();

                // Add user message
                $('#response').append(`
                    <div class="message user">
                        <div class="message-header">
                            <div class="message-icon user-icon">U</div>
                            <span>${time}</span>
                        </div>
                        <div class="message-content">${escapeHtml(prompt)}</div>
                    </div>
                `);

                // Clear input and reset height
                $('#prompt').val('').css('height', 'auto');
                
                // Show loading state
                isLoading = true;
                $('#submit-btn').prop('disabled', true);
                
                // Add loading message
                $('#response').append(`
                    <div class="message assistant" id="loading-message">
                        <div class="message-header">
                            <div class="message-icon assistant-icon">AI</div>
                            <span>${time}</span>
                        </div>
                        <div class="message-content loading">
                            <div class="typing-indicator">
                                <div class="typing-dot"></div>
                                <div class="typing-dot"></div>
                                <div class="typing-dot"></div>
                            </div>
                            <span>Analyzing your documents...</span>
                        </div>
                    </div>
                `);

                // Scroll to bottom
                scrollToBottom();

                // Get CSRF token
                var csrftoken = Cookies.get('csrftoken');

                // AJAX request
                $.ajax({
                    url: '/',
                    type: 'POST',
                    data: JSON.stringify({ prompt: prompt }),
                    contentType: 'application/json',
                    headers: { 'X-CSRFToken': csrftoken },
                    success: function(data) {
                        // Remove loading message
                        $('#loading-message').remove();
                        
                        // Build sources HTML
                        let sourcesHtml = '';
                        if (data.sources && data.sources.length > 0) {
                            sourcesHtml = `
                                <div class="sources-container">
                                    <div class="sources-header">
                                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                                            <polyline points="14,2 14,8 20,8"></polyline>
                                            <line x1="16" y1="13" x2="8" y2="13"></line>
                                            <line x1="16" y1="17" x2="8" y2="17"></line>
                                            <polyline points="10,9 9,9 8,9"></polyline>
                                        </svg>
                                        Sources Found (${data.sources.length})
                                    </div>
                                    <div class="sources-list">
                            `;
                            
                            data.sources.forEach(function(source) {
                                sourcesHtml += `
                                    <div class="source-item">
                                        <div class="source-header">
                                            <div class="source-document">${escapeHtml(source.document_name)}</div>
                                            <div class="source-page">Page ${source.page_number}</div>
                                        </div>
                                        <div class="source-preview">"${escapeHtml(source.content_preview)}"</div>
                                    </div>
                                `;
                            });
                            
                            sourcesHtml += `
                                    </div>
                                </div>
                            `;
                        }
                        
                        // Add response with sources
                        $('#response').append(`
                            <div class="message assistant">
                                <div class="message-header">
                                    <div class="message-icon assistant-icon">AI</div>
                                    <span>${time}</span>
                                </div>
                                <div class="message-content">
                                    ${escapeHtml(data.response)}
                                    ${sourcesHtml}
                                </div>
                            </div>
                        `);
                        
                        scrollToBottom();
                    },
                    error: function() {
                        // Remove loading message and show error
                        $('#loading-message').remove();
                        
                        $('#response').append(`
                            <div class="message assistant">
                                <div class="message-header">
                                    <div class="message-icon assistant-icon">AI</div>
                                    <span>${time}</span>
                                </div>
                                <div class="message-content error-message">
                                    Sorry, something went wrong. Please try again or check your connection.
                                </div>
                            </div>
                        `);
                        
                        scrollToBottom();
                    },
                    complete: function() {
                        isLoading = false;
                        $('#submit-btn').prop('disabled', false);
                    }
                });
            });

            function scrollToBottom() {
                const container = document.getElementById('response');
                container.scrollTop = container.scrollHeight;
            }

            function escapeHtml(text) {
                var map = {
                    '&': '&amp;',
                    '<': '&lt;',
                    '>': '&gt;',
                    '"': '&quot;',
                    "'": '&#039;'
                };
                return text.replace(/[&<>"']/g, function(m) { return map[m]; });
            }
        });