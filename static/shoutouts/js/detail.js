// Main function to load shoutout data
function loadShoutoutDetail() {
    // Show loading spinner, hide other sections
    $('#loading-spinner').show();
    $('#error-message').addClass('d-none');
    $('#shoutout-content').addClass('d-none');
    
    // Make API request
    $.ajax({
        url: apiUrl,
        method: 'GET',
        dataType: 'json',
        success: function(data) {
            if (data.ok) {
                renderShoutout(data);
            } else {
                showError('Failed to load shoutout data.');
            }
        },
        error: function(xhr, status, error) {
            let errorMsg = 'Failed to load shoutout. ';
            if (xhr.status === 404) {
                errorMsg = 'Shoutout not found.';
            } else if (xhr.responseJSON && xhr.responseJSON.error) {
                errorMsg += xhr.responseJSON.error;
            }
            showError(errorMsg);
        },
        complete: function() {
            $('#loading-spinner').hide();
        }
    });
}

// Render shoutout data on the page
function renderShoutout(shoutout) {
    // Format the date
    const date = new Date(shoutout.created_at);
    const formattedDate = date.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
    
    // Create the shoutout HTML
    let shoutoutHTML = `
        <a href="javascript:history.back()" class="back-btn">
            <i class="fas fa-arrow-left me-2"></i> Back to ShoutOuts
        </a>
        
        <div class="shoutout-card">
            <!-- Header with sender info -->
            <div class="shoutout-header">
                <img src="${shoutout.sender_avatar || '/static/default-avatar.png'}" 
                     alt="${shoutout.sender_username}" 
                     class="shoutout-avatar"
                     onerror="this.src='/static/default-avatar.png'">
                <div class="shoutout-user-info">
                    <h5>${shoutout.sender_username}</h5>
                    <p><i class="far fa-clock me-1"></i> ${formattedDate}</p>
                </div>
            </div>
            
            <!-- Shoutout message -->
            <div class="shoutout-content">
                <div class="shoutout-message">${escapeHtml(shoutout.message)}</div>
                
                <!-- Shoutout image if exists -->
                ${shoutout.image_url ? `
                    <img src="${shoutout.image_url}" 
                         alt="Shoutout image" 
                         class="shoutout-image"
                         data-bs-toggle="modal" 
                         data-bs-target="#imageModal"
                         onclick="openImageModal('${shoutout.image_url}')">
                ` : ''}
            </div>
            
            <!-- Reaction buttons -->
            <div class="reaction-buttons">
                <button class="reaction-btn like" onclick="handleReaction('like', ${shoutout.id})">
                    <i class="far fa-thumbs-up"></i>
                    <span class="reaction-count" id="like-count">${shoutout.likes}</span>
                </button>
                <button class="reaction-btn heart" onclick="handleReaction('heart', ${shoutout.id})">
                    <i class="far fa-heart"></i>
                    <span class="reaction-count" id="heart-count">${shoutout.hearts}</span>
                </button>
                <button class="reaction-btn clap" onclick="handleReaction('clap', ${shoutout.id})">
                    <i class="far fa-hand-clap"></i>
                    <span class="reaction-count" id="clap-count">${shoutout.claps}</span>
                </button>
                <button class="reaction-btn comment" onclick="scrollToComments()">
                    <i class="far fa-comment"></i>
                    <span class="reaction-count">${shoutout.comments_count}</span>
                </button>
            </div>
            
            <!-- Recipients section -->
            ${shoutout.recipients.length > 0 ? `
                <div class="recipients-section">
                    <h6 class="recipients-title">
                        <i class="fas fa-users me-2"></i>Recipients
                    </h6>
                    <div class="recipients-list">
                        ${shoutout.recipients.map(recipient => `
                            <div class="recipient-card">
                                <img src="${recipient.avatar || '/static/default-avatar.png'}" 
                                     alt="${recipient.username}" 
                                     class="recipient-avatar"
                                     onerror="this.src='/static/default-avatar.png'">
                                <p class="recipient-username">${recipient.username}</p>
                            </div>
                        `).join('')}
                    </div>
                </div>
            ` : ''}
            
            <!-- Comments section -->
            <div class="comments-section" id="comments-section">
                <div class="comments-header">
                    <h5 class="comments-title">Comments</h5>
                    <span class="comments-count">${shoutout.comments_count}</span>
                </div>
                
                <!-- Comment form -->
                <div class="comment-form">
                    <div class="input-group">
                        <input type="text" 
                               class="form-control" 
                               id="comment-input" 
                               placeholder="Add a comment...">
                        <button class="btn btn-primary" type="button" onclick="postComment(${shoutout.id})">
                            <i class="fas fa-paper-plane"></i>
                        </button>
                    </div>
                </div>
                
                <!-- Comments list (to be loaded separately) -->
                <div id="comments-list" class="comments-list">
                    <div class="text-center py-3 text-muted">
                        <i class="fas fa-comment-dots fa-2x mb-2"></i>
                        <p>No comments yet. Be the first to comment!</p>
                    </div>
                </div>
            </div>
        </div>
        
        <!-- Image Modal -->
        <div class="modal fade image-modal" id="imageModal" tabindex="-1">
            <div class="modal-dialog modal-dialog-centered modal-lg">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">ShoutOut Image</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body text-center">
                        <img id="modal-image" src="" alt="Full size" class="image-modal-img">
                    </div>
                </div>
            </div>
        </div>
    `;
    
    // Insert the HTML into the page
    $('#shoutout-content').html(shoutoutHTML);
    $('#shoutout-content').removeClass('d-none');
}

// Handle reaction button clicks
function handleReaction(type, shoutoutId) {
    // In a real app, you would make an API call here
    // For now, we'll just update the UI
    const countElement = $(`#${type}-count`);
    let currentCount = parseInt(countElement.text());
    
    // Toggle reaction
    const button = $(`.reaction-btn.${type}`);
    if (button.hasClass('active')) {
        // Remove reaction
        currentCount -= 1;
        button.removeClass('active');
        button.find('i').removeClass('fas').addClass('far');
    } else {
        // Add reaction
        currentCount += 1;
        button.addClass('active');
        button.find('i').removeClass('far').addClass('fas');
    }
    
    // Update the count
    countElement.text(currentCount);
    
    // In a real implementation, you would send this to your API
    // sendReactionToAPI(type, shoutoutId);
}

// Post a comment
function postComment(shoutoutId) {
    const commentInput = $('#comment-input');
    const commentText = commentInput.val().trim();
    
    if (!commentText) {
        commentInput.focus();
        return;
    }
    
    // In a real app, you would make an API call here
    // For now, we'll just update the UI
    const commentsList = $('#comments-list');
    
    // Create a new comment element
    const newComment = `
        <div class="comment-item mb-3">
            <div class="d-flex">
                <img src="/static/default-avatar.png" 
                     alt="User" 
                     class="rounded-circle me-2"
                     style="width: 40px; height: 40px;">
                <div class="flex-grow-1">
                    <div class="bg-light p-3 rounded">
                        <div class="d-flex justify-content-between">
                            <strong>You</strong>
                            <small class="text-muted">Just now</small>
                        </div>
                        <p class="mb-0 mt-1">${escapeHtml(commentText)}</p>
                    </div>
                </div>
            </div>
        </div>
    `;
    
    // Add the new comment to the top
    if (commentsList.find('.text-center').length > 0) {
        commentsList.html(newComment);
    } else {
        commentsList.prepend(newComment);
    }
    
    // Update the comment count
    const commentsCount = $('.comments-count');
    const currentCount = parseInt(commentsCount.text());
    commentsCount.text(currentCount + 1);
    
    // Clear the input
    commentInput.val('');
    
    // Show success message
    showToast('Comment posted successfully!');
}

// Scroll to comments section
function scrollToComments() {
    document.getElementById('comments-section').scrollIntoView({
        behavior: 'smooth'
    });
    $('#comment-input').focus();
}

// Open image modal with the specified image
function openImageModal(imageUrl) {
    $('#modal-image').attr('src', imageUrl);
}

// Show error message
function showError(message) {
    $('#error-text').text(message);
    $('#error-message').removeClass('d-none');
}

// Show toast notification
function showToast(message) {
    // Create toast element
    const toast = $(`
        <div class="toast align-items-center text-bg-success border-0" role="alert" aria-live="assertive" aria-atomic="true">
            <div class="d-flex">
                <div class="toast-body">
                    <i class="fas fa-check-circle me-2"></i>${message}
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        </div>
    `);
    
    // Add toast to container
    const toastContainer = $('#toast-container');
    if (toastContainer.length === 0) {
        $('body').append('<div id="toast-container" class="toast-container position-fixed bottom-0 end-0 p-3"></div>');
    }
    
    $('#toast-container').append(toast);
    
    // Initialize and show toast
    const bsToast = new bootstrap.Toast(toast[0]);
    bsToast.show();
    
    // Remove toast after it's hidden
    toast.on('hidden.bs.toast', function() {
        $(this).remove();
    });
}

// Utility function to escape HTML (prevent XSS)
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Initialize when document is ready
$(document).ready(function() {
    // Load shoutout data
    loadShoutoutDetail();
    
    // Set up retry button
    $(document).on('click', '#retry-btn', function() {
        loadShoutoutDetail();
    });
    
    // Allow pressing Enter to post comment
    $(document).on('keypress', '#comment-input', function(e) {
        if (e.which === 13) { // Enter key
            e.preventDefault();
            const shoutoutId = window.shoutoutId;
            postComment(shoutoutId);
        }
    });
});