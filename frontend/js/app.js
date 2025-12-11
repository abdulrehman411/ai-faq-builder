// Configuration
// API_URL is set in config.js or via window.API_URL
// For Netlify: Set API_URL in environment variables
const API_URL = window.API_URL || 'http://localhost:8000';

// State
let currentFAQs = null;
let selectedFiles = [];

// DOM Elements
const tabUrl = document.getElementById('tab-url');
const tabUpload = document.getElementById('tab-upload');
const urlInputSection = document.getElementById('url-input-section');
const uploadInputSection = document.getElementById('upload-input-section');
const urlInput = document.getElementById('url-input');
const fileInput = document.getElementById('file-input');
const fileList = document.getElementById('file-list');
const questionSlider = document.getElementById('question-slider');
const questionCount = document.getElementById('question-count');
const answerStyle = document.getElementById('answer-style');
const generateBtn = document.getElementById('generate-btn');
const progressSection = document.getElementById('progress-section');
const progressBar = document.getElementById('progress-bar');
const progressPercent = document.getElementById('progress-percent');
const resultsSection = document.getElementById('results-section');
const faqList = document.getElementById('faq-list');
const exportSection = document.getElementById('export-section');
const errorModal = document.getElementById('error-modal');
const errorMessage = document.getElementById('error-message');
const errorClose = document.getElementById('error-close');

// Tab Switching
tabUrl.addEventListener('click', () => {
    // Update tab styling
    tabUrl.classList.add('border-b-primary');
    tabUrl.classList.remove('border-b-transparent');
    tabUrl.querySelector('p').classList.add('text-primary');
    tabUrl.querySelector('p').classList.remove('text-gray-500', 'dark:text-gray-400');
    
    tabUpload.classList.remove('border-b-primary');
    tabUpload.classList.add('border-b-transparent');
    tabUpload.querySelector('p').classList.remove('text-primary');
    tabUpload.querySelector('p').classList.add('text-gray-500', 'dark:text-gray-400');
    
    // Show/hide sections
    urlInputSection.classList.remove('hidden');
    uploadInputSection.classList.add('hidden');
});

tabUpload.addEventListener('click', () => {
    // Update tab styling
    tabUpload.classList.add('border-b-primary');
    tabUpload.classList.remove('border-b-transparent');
    tabUpload.querySelector('p').classList.add('text-primary');
    tabUpload.querySelector('p').classList.remove('text-gray-500', 'dark:text-gray-400');
    
    tabUrl.classList.remove('border-b-primary');
    tabUrl.classList.add('border-b-transparent');
    tabUrl.querySelector('p').classList.remove('text-primary');
    tabUrl.querySelector('p').classList.add('text-gray-500', 'dark:text-gray-400');
    
    // Show/hide sections
    uploadInputSection.classList.remove('hidden');
    urlInputSection.classList.add('hidden');
});

// Question Slider
const sliderProgress = document.getElementById('slider-progress');
questionSlider.addEventListener('input', (e) => {
    const value = parseInt(e.target.value);
    questionCount.textContent = value;
    // Update progress bar (5-50 range, so 5 = 0%, 50 = 100%)
    const percent = ((value - 5) / (50 - 5)) * 100;
    sliderProgress.style.width = `${percent}%`;
});

// File Input
fileInput.addEventListener('change', (e) => {
    selectedFiles = Array.from(e.target.files).slice(0, 5);
    updateFileList();
});

function updateFileList() {
    fileList.innerHTML = '';
    selectedFiles.forEach((file, index) => {
        const fileItem = document.createElement('div');
        fileItem.className = 'flex items-center gap-2 p-2 bg-background-light dark:bg-background-dark rounded-lg border border-border-light dark:border-border-dark';
        fileItem.innerHTML = `
            <span class="material-symbols-outlined text-base text-primary">description</span>
            <span class="text-sm flex-1">${file.name}</span>
            <button onclick="removeFile(${index})" class="text-red-500 hover:text-red-700 cursor-pointer">
                <span class="material-symbols-outlined text-base">close</span>
            </button>
        `;
        fileList.appendChild(fileItem);
    });
}

function removeFile(index) {
    selectedFiles.splice(index, 1);
    updateFileList();
    // Update file input
    const dataTransfer = new DataTransfer();
    selectedFiles.forEach(file => dataTransfer.items.add(file));
    fileInput.files = dataTransfer.files;
}

// Generate FAQs
generateBtn.addEventListener('click', async () => {
    const url = urlInput.value.trim();
    const maxFaqs = parseInt(questionSlider.value);
    const style = answerStyle.value;

    // Validation
    if (!url && selectedFiles.length === 0) {
        showError('Please provide either a website URL or upload files');
        return;
    }

    // Show progress
    generateBtn.disabled = true;
    progressSection.classList.remove('hidden');
    resultsSection.classList.add('hidden');
    exportSection.classList.add('hidden');
    updateProgress(5, 'Starting generation...');

    try {
        // First check backend connection
        const healthCheck = await fetch(`${API_URL}/health`);
        if (!healthCheck.ok) {
            throw new Error('Cannot connect to backend. Please make sure the backend server is running.');
        }
        
        updateProgress(10, 'Connecting to backend...');
        let response;
        
        if (selectedFiles.length > 0) {
            // Upload files
            const formData = new FormData();
            selectedFiles.forEach(file => {
                formData.append('files', file);
            });
            if (url) {
                formData.append('domain_url', url);
            }
            formData.append('max_pages', '5');
            formData.append('max_faqs', maxFaqs.toString());
            formData.append('style', style);

            updateProgress(15, 'Uploading files...');
            response = await fetch(`${API_URL}/build_faq_upload`, {
                method: 'POST',
                body: formData
            });
        } else {
            // URL only
            updateProgress(15, 'Sending request to backend...');
            response = await fetch(`${API_URL}/build_faq`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    spec: {
                        domain_url: url || null,
                        file_urls: [],
                        max_pages: 5,
                        max_faqs: maxFaqs,
                        style: style
                    }
                })
            });
        }

        if (!response.ok) {
            let errorMessage = 'Failed to generate FAQs';
            try {
                const errorData = await response.json();
                errorMessage = errorData.detail || errorData.error || errorMessage;
            } catch (e) {
                errorMessage = `Server error: ${response.status} ${response.statusText}`;
            }
            throw new Error(errorMessage);
        }

        updateProgress(30, 'Processing content...');
        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error || 'Failed to generate FAQs');
        }
        
        if (!data.package || !data.package.faqs || data.package.faqs.length === 0) {
            throw new Error('No FAQs were generated. Please try with different content.');
        }

        updateProgress(100, 'Complete!');
        currentFAQs = data.package;
        
        // Display results
        displayFAQs(currentFAQs);
        
        // Show export section
        exportSection.classList.remove('hidden');
        
    } catch (error) {
        console.error('Error:', error);
        showError(error.message || 'An error occurred while generating FAQs');
        progressSection.classList.add('hidden');
    } finally {
        generateBtn.disabled = false;
    }
});

function updateProgress(percent, message) {
    progressBar.style.width = `${percent}%`;
    progressPercent.textContent = `${percent}%`;
    if (message) {
        const messageEl = progressSection.querySelector('p');
        if (messageEl) {
            messageEl.textContent = message;
        }
    }
}

function displayFAQs(package) {
    faqList.innerHTML = '';
    
    const faqs = package.faqs || [];
    if (faqs.length === 0) {
        faqList.innerHTML = '<p class="text-gray-500 text-center py-4">No FAQs generated.</p>';
        resultsSection.classList.remove('hidden');
        return;
    }
    
    faqs.forEach((faq, index) => {
        const faqItem = document.createElement('details');
        faqItem.className = 'group bg-surface-light dark:bg-surface-dark rounded-xl border border-border-light dark:border-border-dark overflow-hidden';
        const answer = faq.answer_md || faq.answer || 'No answer available.';
        const citations = faq.citations || [];
        
        faqItem.innerHTML = `
            <summary class="flex items-center justify-between p-4 cursor-pointer list-none hover:bg-background-light dark:hover:bg-background-dark">
                <span class="font-semibold">${escapeHtml(faq.question || 'Untitled Question')}</span>
                <span class="material-symbols-outlined transition-transform duration-300 group-open:rotate-180">expand_more</span>
            </summary>
            <div class="p-4 border-t border-border-light dark:border-border-dark">
                <p class="text-gray-600 dark:text-gray-300 mb-3">${formatAnswer(answer)}</p>
                ${citations.length > 0 ? `
                    <a href="#" class="text-primary text-sm font-semibold mt-3 inline-flex items-center gap-1 hover:underline" onclick="showCitations(event, ${index}); return false;">
                        Show Citation
                        <span class="material-symbols-outlined text-base">open_in_new</span>
                    </a>
                    <div id="citations-${index}" class="hidden mt-3 pt-3 border-t border-border-light dark:border-border-dark">
                        <p class="text-sm font-semibold mb-2 text-gray-600 dark:text-gray-300">Sources:</p>
                        ${citations.map((cite, i) => `
                            <a href="${escapeHtml(cite)}" target="_blank" rel="noopener" class="text-sm text-primary block mb-1 hover:underline">
                                [${i + 1}] ${escapeHtml(cite)}
                            </a>
                        `).join('')}
                    </div>
                ` : ''}
            </div>
        `;
        faqList.appendChild(faqItem);
    });
    
    resultsSection.classList.remove('hidden');
}

function formatAnswer(answer) {
    if (!answer) return 'No answer available.';
    // Escape HTML first, then convert markdown
    let formatted = escapeHtml(answer);
    // Simple markdown to HTML conversion
    formatted = formatted
        .replace(/\n\n/g, '</p><p class="mb-2">')
        .replace(/\n/g, '<br>')
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        .replace(/\[(\d+)\]/g, '<sup class="text-primary">[$1]</sup>');
    return formatted;
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function showCitations(event, index) {
    if (event) event.preventDefault();
    const citationsDiv = document.getElementById(`citations-${index}`);
    if (citationsDiv) {
        citationsDiv.classList.toggle('hidden');
    }
}

// Export Functions
document.getElementById('export-csv').addEventListener('click', () => {
    if (!currentFAQs) return;
    exportToCSV(currentFAQs);
});

document.getElementById('export-json').addEventListener('click', () => {
    if (!currentFAQs) return;
    exportToJSON(currentFAQs);
});

document.getElementById('export-pdf').addEventListener('click', () => {
    if (!currentFAQs) return;
    exportToPDF(currentFAQs);
});

document.getElementById('deploy-btn').addEventListener('click', () => {
    if (!currentFAQs) return;
    showDeployCode(currentFAQs);
});

function exportToCSV(package) {
    const rows = [
        ['Question', 'Answer', 'Citations', 'Confidence']
    ];
    
    const faqs = package.faqs || [];
    faqs.forEach(faq => {
        rows.push([
            faq.question || '',
            (faq.answer_md || faq.answer || '').replace(/\n/g, ' '),
            faq.citations ? faq.citations.join('; ') : '',
            (faq.confidence || 0).toFixed(2)
        ]);
    });
    
    const csv = rows.map(row => 
        row.map(cell => `"${String(cell).replace(/"/g, '""')}"`).join(',')
    ).join('\n');
    
    downloadFile(csv, 'faq.csv', 'text/csv');
}

function exportToJSON(package) {
    // Handle both computed fields and direct properties
    const faqCount = package.faq_count || (package.faqs ? package.faqs.length : 0);
    const avgConfidence = package.average_confidence || 
        (package.faqs && package.faqs.length > 0 
            ? package.faqs.reduce((sum, f) => sum + (f.confidence || 0), 0) / package.faqs.length 
            : 0);
    
    const json = JSON.stringify({
        metadata: {
            generated_at: package.generated_at || new Date().toISOString(),
            faq_count: faqCount,
            total_sources: package.total_sources || 0,
            style: package.style || 'concise',
            average_confidence: avgConfidence
        },
        faqs: (package.faqs || []).map(faq => ({
            question: faq.question,
            answer: faq.answer_md || faq.answer,
            citations: faq.citations || [],
            confidence: faq.confidence || 0
        }))
    }, null, 2);
    
    downloadFile(json, 'faq.json', 'application/json');
}

function exportToPDF(package) {
    // For PDF, we'll generate HTML and let the browser print it
    const html = generatePDFHTML(package);
    const blob = new Blob([html], { type: 'text/html' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'faq.html';
    a.click();
    URL.revokeObjectURL(url);
    
    // Show instructions
    alert('HTML file downloaded. Open it in your browser and use Print > Save as PDF to create a PDF file.');
}

function generatePDFHTML(package) {
    const faqCount = package.faq_count || (package.faqs ? package.faqs.length : 0);
    const generatedAt = package.generated_at ? new Date(package.generated_at).toLocaleString() : new Date().toLocaleString();
    const totalSources = package.total_sources || 0;
    const faqs = package.faqs || [];
    
    return `<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>FAQ - ${faqCount} Questions</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }
        h1 { color: #2c3e50; }
        .faq-item { margin-bottom: 30px; }
        .question { font-weight: bold; font-size: 1.1em; margin-bottom: 10px; }
        .answer { margin-bottom: 10px; line-height: 1.6; }
        .citations { font-size: 0.9em; color: #666; margin-top: 10px; }
    </style>
</head>
<body>
    <h1>Frequently Asked Questions</h1>
    <p>Generated on ${generatedAt}</p>
    <p>${faqCount} FAQs from ${totalSources} sources</p>
    <hr>
    ${faqs.map((faq, i) => `
        <div class="faq-item">
            <div class="question">${i + 1}. ${faq.question}</div>
            <div class="answer">${(faq.answer_md || faq.answer || '').replace(/\n/g, '<br>')}</div>
            ${faq.citations && faq.citations.length > 0 ? `
                <div class="citations">
                    <strong>Sources:</strong> ${faq.citations.map((c, j) => `[${j + 1}] ${c}`).join(', ')}
                </div>
            ` : ''}
        </div>
    `).join('')}
</body>
</html>`;
}

function showDeployCode(package) {
    const html = generateDeployHTML(package);
    const code = `<pre style="background: #f4f4f4; padding: 1rem; border-radius: 0.5rem; overflow-x: auto;"><code>${escapeHtml(html)}</code></pre>`;
    
    const modal = document.createElement('div');
    modal.className = 'fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50';
    modal.innerHTML = `
        <div class="bg-white dark:bg-gray-800 rounded-lg p-6 max-w-4xl w-full mx-4 max-h-[90vh] overflow-y-auto">
            <h3 class="text-lg font-bold mb-4">Deploy Code</h3>
            <p class="text-sm text-gray-600 mb-4">Copy this HTML code and paste it into your website:</p>
            ${code}
            <div class="mt-4 flex gap-2">
                <button id="copy-code" class="flex-1 bg-primary text-white rounded-lg py-2 hover:opacity-90">Copy Code</button>
                <button id="close-deploy" class="flex-1 bg-gray-200 text-gray-800 rounded-lg py-2 hover:bg-gray-300">Close</button>
            </div>
        </div>
    `;
    
    document.body.appendChild(modal);
    
    document.getElementById('copy-code').addEventListener('click', () => {
        navigator.clipboard.writeText(html).then(() => {
            alert('Code copied to clipboard!');
        });
    });
    
    document.getElementById('close-deploy').addEventListener('click', () => {
        document.body.removeChild(modal);
    });
    
    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            document.body.removeChild(modal);
        }
    });
}

function generateDeployHTML(package) {
    return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>FAQ</title>
    <style>
        .faq-container { max-width: 800px; margin: 0 auto; padding: 20px; font-family: Arial, sans-serif; }
        .faq-item { margin-bottom: 20px; border: 1px solid #e0e0e0; border-radius: 8px; overflow: hidden; }
        .faq-question { padding: 15px; font-weight: 600; background: #f8f9fa; cursor: pointer; }
        .faq-answer { padding: 15px; display: none; }
        .faq-item.active .faq-answer { display: block; }
        .citation-link { color: #4A90E2; font-size: 0.875rem; text-decoration: none; }
    </style>
</head>
<body>
    <div class="faq-container">
        <h1>Frequently Asked Questions</h1>
        ${package.faqs.map((faq, i) => `
            <div class="faq-item">
                <div class="faq-question" onclick="this.parentElement.classList.toggle('active')">
                    ${faq.question}
                </div>
                <div class="faq-answer">
                    ${faq.answer_md.replace(/\n/g, '<br>')}
                    ${faq.citations && faq.citations.length > 0 ? `
                        <div style="margin-top: 10px;">
                            <a href="#" class="citation-link">Show Citations</a>
                            <div style="margin-top: 5px; font-size: 0.875rem; color: #666;">
                                ${faq.citations.map((c, j) => `<a href="${c}" target="_blank">[${j + 1}] ${c}</a>`).join('<br>')}
                            </div>
                        </div>
                    ` : ''}
                </div>
            </div>
        `).join('')}
    </div>
</body>
    </html>`;
}

function downloadFile(content, filename, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
}

function showError(message) {
    errorMessage.textContent = message;
    errorModal.classList.remove('hidden');
    errorModal.classList.add('flex');
}

errorClose.addEventListener('click', () => {
    errorModal.classList.add('hidden');
    errorModal.classList.remove('flex');
});

errorModal.addEventListener('click', (e) => {
    if (e.target === errorModal) {
        errorModal.classList.add('hidden');
        errorModal.classList.remove('flex');
    }
});

// Check backend connection
async function checkBackendConnection() {
    try {
        const response = await fetch(`${API_URL}/health`, {
            method: 'GET',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        if (response.ok) {
            const data = await response.json();
            console.log('✅ Backend connected:', data);
            return true;
        } else {
            console.warn('⚠️ Backend health check failed:', response.status);
            return false;
        }
    } catch (error) {
        console.error('❌ Cannot connect to backend:', error);
        console.error(`Make sure the backend is running on ${API_URL}`);
        return false;
    }
}

// Initialize slider on page load
document.addEventListener('DOMContentLoaded', async () => {
    const sliderProgress = document.getElementById('slider-progress');
    const questionSlider = document.getElementById('question-slider');
    if (sliderProgress && questionSlider) {
        const value = parseInt(questionSlider.value);
        const percent = ((value - 5) / (50 - 5)) * 100;
        sliderProgress.style.width = `${percent}%`;
    }
    
    // Check backend connection
    const isConnected = await checkBackendConnection();
    if (!isConnected) {
        // Show a subtle warning (not blocking)
        console.warn('Backend connection check failed. FAQ generation may not work.');
    }
});

// Make removeFile available globally
window.removeFile = removeFile;
window.showCitations = showCitations;

