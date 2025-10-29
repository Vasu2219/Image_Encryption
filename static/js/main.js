// Modern Image Encryption Interface JavaScript
document.addEventListener('DOMContentLoaded', () => {
    // Global state
    let currentTab = 'home';
    let uploadedImage = null;
    let encryptedData = null;
    let decryptedImage = null;
    let isPartialMode = false;
    let selection = null; // { x, y, width, height } in normalized coordinates (0-1)
    let isSelecting = false;
    let selectionCanvas = null;
    let selectionCtx = null;

    // DOM Elements
    const navLinks = document.querySelectorAll('.nav-link');
    const tabContents = document.querySelectorAll('.tab-content');
    const statusMessage = document.getElementById('status-message');
    const loadingOverlay = document.getElementById('loading-overlay');

    // Encryption elements
    const uploadArea = document.getElementById('upload-area');
    const imageInput = document.getElementById('image-input');
    const encryptBtn = document.getElementById('encrypt-btn');
    const originalImage = document.getElementById('original-image');
    const encryptedImage = document.getElementById('encrypted-image');
    const downloadSection = document.getElementById('download-section');
    const downloadBtn = document.getElementById('download-btn');

    // Decryption elements
    const decryptUploadArea = document.getElementById('decrypt-upload-area');
    const zipInput = document.getElementById('zip-input');
    const decryptBtn = document.getElementById('decrypt-btn');
    const decryptEncryptedImage = document.getElementById('decrypt-encrypted-image');
    const decryptedImageElement = document.getElementById('decrypted-image');
    const decryptDownloadSection = document.getElementById('decrypt-download-section');
    const decryptDownloadBtn = document.getElementById('decrypt-download-btn');

    // Partial encryption elements
    const fullModeBtn = document.getElementById('full-mode-btn');
    const partialModeBtn = document.getElementById('partial-mode-btn');
    const selectionSection = document.getElementById('selection-section');
    const encryptPartialBtn = document.getElementById('encrypt-partial-btn');
    const clearSelectionBtn = document.getElementById('clear-selection-btn');
    const selectionInfo = document.getElementById('selection-info');
    const selectionCoords = document.getElementById('selection-coords');
    const fullInstructions = document.getElementById('full-instructions');
    const partialInstructions = document.getElementById('partial-instructions');


    // Patient name input
    const patientNameInput = document.getElementById('patient-name');

    // Webcam Capture Elements
    const webcamBtn = document.getElementById('webcam-btn');
    const webcamContainer = document.getElementById('webcam-container');
    const webcamVideo = document.getElementById('webcam-video');
    const captureBtn = document.getElementById('capture-btn');
    const closeWebcamBtn = document.getElementById('close-webcam-btn');
    const webcamCanvas = document.getElementById('webcam-canvas');
    let webcamStream = null;

    // YOLO Detection Elements
    const yoloDetectBtn = document.getElementById('yolo-detect-btn');
    const yoloExtractBtn = document.getElementById('yolo-extract-btn');

    // Custom Shape Selection Elements
    const customShapeBtn = document.getElementById('custom-shape-btn');
    const shapeSelectionContainer = document.getElementById('shape-selection-container');
    const shapeCanvas = document.getElementById('shape-canvas');
    const drawingCanvas = document.getElementById('drawing-canvas');
    const drawModeBtn = document.getElementById('draw-mode-btn');
    const eraseModeBtn = document.getElementById('erase-mode-btn');
    const clearCanvasBtn = document.getElementById('clear-canvas-btn');
    const encryptShapeBtn = document.getElementById('encrypt-shape-btn');
    const extractShapeBtn = document.getElementById('extract-shape-btn');
    
    // Metrics Elements
    const metricsSection = document.getElementById('metrics-section');
    const calculateMetricsBtn = document.getElementById('calculate-metrics-btn');
    const metricsLoading = document.getElementById('metrics-loading');
    const metricsResults = document.getElementById('metrics-results');
    const metricsChart = document.getElementById('metrics-chart');
    const downloadChartBtn = document.getElementById('download-chart-btn');
    
    // Custom shape drawing variables
    let isDrawing = false;
    let drawMode = 'draw'; // 'draw' or 'erase'
    let brushSize = 10;

    // Debug: Check if elements are found
    console.log('Decryption elements found:', {
        decryptUploadArea: !!decryptUploadArea,
        zipInput: !!zipInput,
        decryptBtn: !!decryptBtn,
        decryptEncryptedImage: !!decryptEncryptedImage,
        decryptedImageElement: !!decryptedImageElement,
        decryptDownloadSection: !!decryptDownloadSection,
        decryptDownloadBtn: !!decryptDownloadBtn
    });

    // Utility Functions
    function showStatus(message, type = 'info') {
        statusMessage.className = `status-message ${type}`;
        statusMessage.querySelector('.status-text').textContent = message;
        statusMessage.style.display = 'block';
        
        setTimeout(() => {
            statusMessage.style.display = 'none';
        }, 5000);
    }

    function showLoading(show = true) {
        loadingOverlay.style.display = show ? 'flex' : 'none';
    }

    function switchTab(tabName) {
        if (tabName.startsWith('#')) tabName = tabName.slice(1);
        const navLinks = document.querySelectorAll('.nav-link');
        navLinks.forEach(link => {
            link.classList.remove('active');
            if (link.dataset.tab === tabName) {
                link.classList.add('active');
            }
        });
        const tabContents = document.querySelectorAll('.tab-content');
        tabContents.forEach(content => {
            content.classList.remove('active');
            if (content.id === tabName) {
                content.classList.add('active');
            }
        });
    }
    window.switchTab = switchTab;

    function downloadFile(data, filename, type = 'application/octet-stream') {
        const blob = new Blob([data], { type });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }

    // Tab Navigation
    navLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const tabName = link.dataset.tab;
            switchTab(tabName);
        });
    });

    // Encryption Tab Functionality
    function setupEncryptionTab() {
        // Drag and drop for image upload
        uploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadArea.classList.add('dragover');
        });

        uploadArea.addEventListener('dragleave', () => {
            uploadArea.classList.remove('dragover');
        });

        uploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadArea.classList.remove('dragover');
            
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                handleImageUpload(files[0]);
            }
        });

        // Click to upload
        uploadArea.addEventListener('click', () => {
            imageInput.click();
        });

        imageInput.addEventListener('change', (e) => {
            if (e.target.files.length > 0) {
                handleImageUpload(e.target.files[0]);
            }
        });

        // Encrypt button
        encryptBtn.addEventListener('click', handleEncryption);

        // Download button
        downloadBtn.addEventListener('click', () => {
            if (encryptedData) {
                const zipData = atob(encryptedData.zip_file);
                const zipArray = new Uint8Array(zipData.length);
                for (let i = 0; i < zipData.length; i++) {
                    zipArray[i] = zipData.charCodeAt(i);
                }
                const patientName = patientNameInput.value.trim() || 'encrypted';
                const filename = `${patientName}_encrypted_package.zip`;
                downloadFile(zipArray, filename);
            }
        });

        // Partial encryption mode toggle
        fullModeBtn.addEventListener('click', () => {
            switchToFullMode();
        });

        partialModeBtn.addEventListener('click', () => {
            switchToPartialMode();
        });

        // Partial encryption buttons
        encryptPartialBtn.addEventListener('click', handlePartialEncryption);
        clearSelectionBtn.addEventListener('click', clearSelection);
        
        // YOLO detection button
        yoloDetectBtn.addEventListener('click', handleYoloEncryption);
        
        // YOLO extraction button
        yoloExtractBtn.addEventListener('click', handleYoloExtraction);
        
        // Custom shape selection buttons
        customShapeBtn.addEventListener('click', showCustomShapeSelection);
        drawModeBtn.addEventListener('click', () => setDrawMode('draw'));
        eraseModeBtn.addEventListener('click', () => setDrawMode('erase'));
        clearCanvasBtn.addEventListener('click', clearDrawingCanvas);
        encryptShapeBtn.addEventListener('click', handleCustomShapeEncryption);
        extractShapeBtn.addEventListener('click', handleCustomShapeExtraction);
        
        // Metrics button
        if (calculateMetricsBtn) {
            calculateMetricsBtn.addEventListener('click', handleMetricsCalculation);
        }
        
        // Download chart button
        if (downloadChartBtn) {
            downloadChartBtn.addEventListener('click', downloadMetricsChart);
        }
    }

    function handleImageUpload(file) {
        if (!file.type.startsWith('image/')) {
            showStatus('Please select a valid image file.', 'error');
            return;
        }

        const reader = new FileReader();
        reader.onload = (e) => {
            uploadedImage = e.target.result;
            originalImage.src = uploadedImage;
            encryptBtn.disabled = false;
            yoloDetectBtn.disabled = false;  // Enable YOLO button
            yoloExtractBtn.disabled = false;  // Enable YOLO extract button
            customShapeBtn.disabled = false;  // Enable custom shape button
            
            // Setup selection canvas for partial mode
            setupSelectionCanvas(uploadedImage);
            
            showStatus('Image uploaded successfully! Choose encryption mode and proceed.', 'success');
        };
        reader.readAsDataURL(file);
    }

    function switchToFullMode() {
        isPartialMode = false;
        fullModeBtn.classList.add('active');
        partialModeBtn.classList.remove('active');
        selectionSection.style.display = 'none';
        fullInstructions.style.display = 'flex';
        partialInstructions.style.display = 'none';
        encryptBtn.style.display = 'inline-block';
    }

    function switchToPartialMode() {
        isPartialMode = true;
        partialModeBtn.classList.add('active');
        fullModeBtn.classList.remove('active');
        selectionSection.style.display = 'block';
        fullInstructions.style.display = 'none';
        partialInstructions.style.display = 'flex';
        encryptBtn.style.display = 'none';
        
        if (uploadedImage) {
            setupSelectionCanvas(uploadedImage);
        }
    }

    function setupSelectionCanvas(imageSrc) {
        const canvas = document.getElementById('selection-canvas');
        if (!canvas) return;
        
        selectionCanvas = canvas;
        selectionCtx = canvas.getContext('2d');
        
        const img = new Image();
        img.onload = () => {
            // Set canvas size to match image aspect ratio
            const maxWidth = 500;
            const maxHeight = 400;
            let width = img.width;
            let height = img.height;
            
            if (width > maxWidth) {
                height = (height * maxWidth) / width;
                width = maxWidth;
            }
            if (height > maxHeight) {
                width = (width * maxHeight) / height;
                height = maxHeight;
            }
            
            canvas.width = width;
            canvas.height = height;
            canvas.style.width = width + 'px';
            canvas.style.height = height + 'px';
            
            // Draw image
            selectionCtx.drawImage(img, 0, 0, width, height);
            
            // Setup selection event listeners
            setupSelectionEvents();
        };
        img.src = imageSrc;
    }

    function setupSelectionEvents() {
        if (!selectionCanvas) return;
        
        let startX, startY, endX, endY;
        
        selectionCanvas.addEventListener('mousedown', (e) => {
            isSelecting = true;
            const rect = selectionCanvas.getBoundingClientRect();
            startX = e.clientX - rect.left;
            startY = e.clientY - rect.top;
        });
        
        selectionCanvas.addEventListener('mousemove', (e) => {
            if (!isSelecting) return;
            
            const rect = selectionCanvas.getBoundingClientRect();
            endX = e.clientX - rect.left;
            endY = e.clientY - rect.top;
            
            // Redraw image and selection
            redrawCanvasWithSelection(startX, startY, endX, endY);
        });
        
        selectionCanvas.addEventListener('mouseup', (e) => {
            if (!isSelecting) return;
            
            isSelecting = false;
            const rect = selectionCanvas.getBoundingClientRect();
            endX = e.clientX - rect.left;
            endY = e.clientY - rect.top;
            
            // Calculate selection in normalized coordinates
            const width = Math.abs(endX - startX);
            const height = Math.abs(endY - startY);
            const x = Math.min(startX, endX);
            const y = Math.min(startY, endY);
            
            if (width > 5 && height > 5) { // Minimum selection size
                selection = {
                    x: x / selectionCanvas.width,
                    y: y / selectionCanvas.height,
                    width: width / selectionCanvas.width,
                    height: height / selectionCanvas.height
                };
                
                encryptPartialBtn.disabled = false;
                showSelectionInfo(x, y, width, height);
            }
            
            redrawCanvasWithSelection(startX, startY, endX, endY);
        });
        
        // Handle mouse leave to stop selection
        selectionCanvas.addEventListener('mouseleave', () => {
            isSelecting = false;
        });
    }

    function redrawCanvasWithSelection(startX, startY, endX, endY) {
        if (!selectionCanvas || !selectionCtx || !uploadedImage) return;
        
        const img = new Image();
        img.onload = () => {
            // Clear and redraw image
            selectionCtx.clearRect(0, 0, selectionCanvas.width, selectionCanvas.height);
            selectionCtx.drawImage(img, 0, 0, selectionCanvas.width, selectionCanvas.height);
            
            // Draw selection rectangle
            if (isSelecting || selection) {
                const x = isSelecting ? Math.min(startX, endX) : selection.x * selectionCanvas.width;
                const y = isSelecting ? Math.min(startY, endY) : selection.y * selectionCanvas.height;
                const width = isSelecting ? Math.abs(endX - startX) : selection.width * selectionCanvas.width;
                const height = isSelecting ? Math.abs(endY - startY) : selection.height * selectionCanvas.height;
                
                selectionCtx.strokeStyle = '#007bff';
                selectionCtx.lineWidth = 2;
                selectionCtx.setLineDash([5, 5]);
                selectionCtx.strokeRect(x, y, width, height);
                
                // Fill with semi-transparent overlay
                selectionCtx.fillStyle = 'rgba(0, 123, 255, 0.1)';
                selectionCtx.fillRect(x, y, width, height);
            }
        };
        img.src = uploadedImage;
    }

    function showSelectionInfo(x, y, width, height) {
        selectionCoords.textContent = `X: ${Math.round(x)}, Y: ${Math.round(y)}, Width: ${Math.round(width)}, Height: ${Math.round(height)}`;
        selectionInfo.style.display = 'block';
    }

    function clearSelection() {
        selection = null;
        encryptPartialBtn.disabled = true;
        selectionInfo.style.display = 'none';
        
        if (uploadedImage) {
            setupSelectionCanvas(uploadedImage);
        }
    }

    async function handlePartialEncryption() {
        if (!uploadedImage || !selection) {
            showStatus('Please upload an image and make a selection first.', 'error');
            return;
        }
        
        const patientName = patientNameInput.value.trim() || 'encrypted_partial';
        showLoading(true);
        
        try {
            const response = await fetch('/encrypt_partial', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    image: uploadedImage,
                    selection_box: selection,
                    patient_name: patientName
                })
            });
            
            const result = await response.json();
            
            if (result.status === 'success') {
                encryptedData = result;
                encryptedImage.src = result.encrypted_image;
                downloadSection.style.display = 'block';
                showMetricsSection();
                showStatus(result.message, 'success');
            } else {
                showStatus(result.message, 'error');
            }
        } catch (error) {
            showStatus('Partial encryption failed. Please try again.', 'error');
            console.error('Partial encryption error:', error);
        } finally {
            showLoading(false);
        }
    }

    async function handleEncryption() {
        if (!uploadedImage) {
            showStatus('Please upload an image first.', 'error');
            return;
        }
        const patientName = patientNameInput.value.trim() || 'encrypted';
        showLoading(true);
        try {
            const response = await fetch('/encrypt', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    image: uploadedImage,
                    patient_name: patientName
                })
            });
            const result = await response.json();
            if (result.status === 'success') {
                encryptedData = result;
                encryptedImage.src = result.encrypted_image;
                downloadSection.style.display = 'block';
                showMetricsSection();
                showStatus(result.message, 'success');
            } else {
                showStatus(result.message, 'error');
            }
        } catch (error) {
            showStatus('Encryption failed. Please try again.', 'error');
            console.error('Encryption error:', error);
        } finally {
            showLoading(false);
        }
    }

    // Decryption Tab Functionality
    function setupDecryptionTab() {
        console.log('Setting up decryption tab...');
        
        // Drag and drop for ZIP upload (without animation)
        decryptUploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            // No visual feedback for decryption upload
        });

        decryptUploadArea.addEventListener('dragleave', (e) => {
            // No visual feedback for decryption upload
        });

        decryptUploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            console.log('File dropped:', e.dataTransfer.files);
            
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                handleZipUpload(files[0]);
            }
        });

        // Click to upload
        decryptUploadArea.addEventListener('click', () => {
            console.log('Upload area clicked');
            zipInput.click();
        });

        zipInput.addEventListener('change', (e) => {
            console.log('File input changed:', e.target.files);
            if (e.target.files.length > 0) {
                handleZipUpload(e.target.files[0]);
            }
        });

        // Decrypt button
        decryptBtn.addEventListener('click', handleDecryption);

        // Download decrypted image
        decryptDownloadBtn.addEventListener('click', () => {
            if (decryptedImage) {
                const link = document.createElement('a');
                link.href = decryptedImage;
                link.download = 'decrypted_image.png';
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
            }
        });
        
        console.log('Decryption tab setup complete');
    }

    function handleZipUpload(file) {
        if (!file.name.endsWith('.zip')) {
            showStatus('Please select a valid ZIP file.', 'error');
            return;
        }

        const reader = new FileReader();
        reader.onload = (e) => {
            try {
                // Convert ArrayBuffer to base64 more reliably
                const arrayBuffer = e.target.result;
                const uint8Array = new Uint8Array(arrayBuffer);
                let binaryString = '';
                for (let i = 0; i < uint8Array.length; i++) {
                    binaryString += String.fromCharCode(uint8Array[i]);
                }
                const base64 = btoa(binaryString);
                
                encryptedData = { zip_file: base64 };
                decryptBtn.disabled = false;
                showStatus('ZIP file uploaded successfully! Click "Decrypt Image" to proceed.', 'success');
                
                // Debug log
                console.log('ZIP file uploaded:', file.name, 'Size:', file.size, 'Base64 length:', base64.length);
            } catch (error) {
                console.error('Error processing ZIP file:', error);
                showStatus('Error processing ZIP file. Please try again.', 'error');
            }
        };
        
        reader.onerror = () => {
            showStatus('Error reading ZIP file. Please try again.', 'error');
        };
        
        reader.readAsArrayBuffer(file);
    }

    async function handleDecryption() {
        if (!encryptedData) {
            showStatus('Please upload a ZIP file first.', 'error');
            return;
        }

        showLoading(true);
        try {
            console.log('Sending universal decryption request...');
            
            // Use universal decryption that handles all encryption types
            let response = await fetch('/decrypt_universal', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    zip_file: encryptedData.zip_file
                })
            });

            let result = await response.json();

            console.log('Response status:', response.status);
            console.log('Universal decryption result:', result);

            if (result.status === 'success') {
                decryptedImage = result.decrypted_image;
                // Show both encrypted and decrypted images
                decryptEncryptedImage.src = result.encrypted_image;
                decryptEncryptedImage.style.display = 'block';
                decryptedImageElement.src = result.decrypted_image;
                decryptedImageElement.style.display = 'block';
                decryptDownloadSection.style.display = 'block';
                showStatus(result.message, 'success');
            } else {
                showStatus(result.message, 'error');
            }
        } catch (error) {
            showStatus('Decryption failed. Please try again.', 'error');
            console.error('Decryption error:', error);
        } finally {
            showLoading(false);
        }
    }

    // Webcam Capture Logic
    webcamBtn.addEventListener('click', async () => {
        if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
            try {
                webcamStream = await navigator.mediaDevices.getUserMedia({ video: true });
                webcamVideo.srcObject = webcamStream;
                webcamContainer.style.display = 'block';
                webcamBtn.style.display = 'none';
            } catch (err) {
                showStatus('Unable to access webcam: ' + err.message, 'error');
            }
        } else {
            showStatus('Webcam not supported in this browser.', 'error');
        }
    });

    closeWebcamBtn.addEventListener('click', () => {
        if (webcamStream) {
            webcamStream.getTracks().forEach(track => track.stop());
        }
        webcamContainer.style.display = 'none';
        webcamBtn.style.display = 'inline-block';
    });

    captureBtn.addEventListener('click', () => {
        webcamCanvas.getContext('2d').drawImage(webcamVideo, 0, 0, webcamCanvas.width, webcamCanvas.height);
        const dataUrl = webcamCanvas.toDataURL('image/png');
        uploadedImage = dataUrl;
        originalImage.src = dataUrl;
        encryptBtn.disabled = false;
        yoloDetectBtn.disabled = false;  // Enable YOLO button
        showStatus('Image captured from webcam! Click "Encrypt Image" or try "YOLO Smart Detect" to proceed.', 'success');
        // Hide webcam after capture
        if (webcamStream) {
            webcamStream.getTracks().forEach(track => track.stop());
        }
        webcamContainer.style.display = 'none';
        webcamBtn.style.display = 'inline-block';
    });

    // Initialize tabs
    function initTabs() {
        setupEncryptionTab();
        setupDecryptionTab();
    }

    // Keyboard shortcuts
    document.addEventListener('keydown', (e) => {
        if (e.ctrlKey || e.metaKey) {
            switch (e.key) {
                case '1':
                    e.preventDefault();
                    switchTab('home');
                    break;
                case '2':
                    e.preventDefault();
                    switchTab('encrypt');
                    break;
                case '3':
                    e.preventDefault();
                    switchTab('decrypt');
                    break;
                case '4':
                    e.preventDefault();
                    switchTab('how-it-works');
                    break;
            }
        }
    });

    // Initialize the application
    initTabs();

    // Removed cursor-following animations for better user experience

    // Add smooth scrolling for anchor links
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });

    // Add loading animations for images
    function addImageLoadingAnimation() {
        const images = document.querySelectorAll('img');
        images.forEach(img => {
            img.addEventListener('load', () => {
                img.style.opacity = '0';
                img.style.transform = 'scale(0.8)';
                setTimeout(() => {
                    img.style.transition = 'all 0.3s ease';
                    img.style.opacity = '1';
                    img.style.transform = 'scale(1)';
                }, 100);
            });
        });
    }

    addImageLoadingAnimation();

    // Add particle effect for hero section
    function createParticles() {
        const heroSection = document.querySelector('.hero-section');
        if (!heroSection) return;

        for (let i = 0; i < 50; i++) {
            const particle = document.createElement('div');
            particle.className = 'particle';
            particle.style.cssText = `
                position: absolute;
                width: 2px;
                height: 2px;
                background: var(--primary-color);
                border-radius: 50%;
                opacity: 0.3;
                pointer-events: none;
                animation: float ${3 + Math.random() * 4}s infinite ease-in-out;
                left: ${Math.random() * 100}%;
                top: ${Math.random() * 100}%;
            `;
            heroSection.appendChild(particle);
        }
    }

    // Add CSS for particles
    const style = document.createElement('style');
    style.textContent = `
        @keyframes float {
            0%, 100% { transform: translateY(0px) rotate(0deg); opacity: 0.3; }
            50% { transform: translateY(-20px) rotate(180deg); opacity: 0.6; }
        }
        
        .hero-section {
            position: relative;
            overflow: hidden;
        }
        
        .particle {
            z-index: 1;
        }
    `;
    document.head.appendChild(style);

    // Initialize particles
    createParticles();

    // Custom Shape Selection Functions
    function showCustomShapeSelection() {
        if (!uploadedImage) {
            showStatus('Please upload an image first.', 'error');
            return;
        }
        
        shapeSelectionContainer.style.display = 'block';
        setupCustomShapeCanvas();
    }
    
    function setupCustomShapeCanvas() {
        const img = new Image();
        img.onload = function() {
            // Set canvas size to match image
            const maxWidth = 600;
            const scale = Math.min(maxWidth / img.width, maxWidth / img.height);
            const width = img.width * scale;
            const height = img.height * scale;
            
            shapeCanvas.width = width;
            shapeCanvas.height = height;
            drawingCanvas.width = width;
            drawingCanvas.height = height;
            
            // Draw image on shape canvas
            const ctx = shapeCanvas.getContext('2d');
            ctx.drawImage(img, 0, 0, width, height);
            
            // Setup drawing canvas for selection
            setupDrawingEvents();
        };
        img.src = uploadedImage;
    }
    
    function setupDrawingEvents() {
        const ctx = drawingCanvas.getContext('2d');
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        
        drawingCanvas.addEventListener('mousedown', startDrawing);
        drawingCanvas.addEventListener('mousemove', draw);
        drawingCanvas.addEventListener('mouseup', stopDrawing);
        drawingCanvas.addEventListener('mouseout', stopDrawing);
    }
    
    function startDrawing(e) {
        isDrawing = true;
        const ctx = drawingCanvas.getContext('2d');
        ctx.beginPath();
        ctx.moveTo(e.offsetX, e.offsetY);
    }
    
    function draw(e) {
        if (!isDrawing) return;
        
        const ctx = drawingCanvas.getContext('2d');
        ctx.lineWidth = brushSize;
        
        if (drawMode === 'draw') {
            ctx.globalCompositeOperation = 'source-over';
            ctx.strokeStyle = 'rgba(255, 0, 0, 0.5)';
        } else if (drawMode === 'erase') {
            ctx.globalCompositeOperation = 'destination-out';
        }
        
        ctx.lineTo(e.offsetX, e.offsetY);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(e.offsetX, e.offsetY);
        
        // Enable encrypt and extract buttons if there's any selection
        const imageData = ctx.getImageData(0, 0, drawingCanvas.width, drawingCanvas.height);
        const hasSelection = imageData.data.some(pixel => pixel > 0);
        encryptShapeBtn.disabled = !hasSelection;
        extractShapeBtn.disabled = !hasSelection;
    }
    
    function stopDrawing() {
        isDrawing = false;
    }
    
    function setDrawMode(mode) {
        drawMode = mode;
        drawModeBtn.classList.toggle('active', mode === 'draw');
        eraseModeBtn.classList.toggle('active', mode === 'erase');
        
        if (mode === 'draw') {
            drawingCanvas.style.cursor = 'crosshair';
        } else {
            drawingCanvas.style.cursor = 'grab';
        }
    }
    
    function clearDrawingCanvas() {
        const ctx = drawingCanvas.getContext('2d');
        ctx.clearRect(0, 0, drawingCanvas.width, drawingCanvas.height);
        encryptShapeBtn.disabled = true;
        extractShapeBtn.disabled = true;
    }
    
    async function handleCustomShapeEncryption() {
        if (!uploadedImage) {
            showStatus('Please upload an image first.', 'error');
            return;
        }
        
        // Get the selection mask from drawing canvas
        const ctx = drawingCanvas.getContext('2d');
        const imageData = ctx.getImageData(0, 0, drawingCanvas.width, drawingCanvas.height);
        
        // Convert selection to mask
        const mask = [];
        for (let i = 0; i < imageData.data.length; i += 4) {
            // Check if pixel has any alpha (red selection)
            mask.push(imageData.data[i + 3] > 0);
        }
        
        if (!mask.some(pixel => pixel)) {
            showStatus('Please draw a selection first.', 'error');
            return;
        }
        
        showLoading(true);
        encryptShapeBtn.disabled = true;
        extractShapeBtn.disabled = true;
        
        try {
            const patientName = patientNameInput.value.trim() || 'custom_shape_encrypted';
            
            // Create payload with mask data
            const payload = {
                image: uploadedImage.split(',')[1],
                patient_name: patientName,
                custom_mask: mask,
                canvas_width: drawingCanvas.width,
                canvas_height: drawingCanvas.height
            };
            
            const response = await fetch('/encrypt_custom_shape', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(payload)
            });
            
            const data = await response.json();
            
            if (data.status === 'success') {
                // Show results
                encryptedImage.src = data.encrypted_image;
                encryptedImage.style.display = 'block';
                
                // Store for download
                encryptedData = data;
                downloadSection.style.display = 'block';
                showMetricsSection();
                
                showStatus('✅ Custom shape encrypted successfully!', 'success');
            } else {
                showStatus(data.message, 'error');
            }
            
        } catch (error) {
            console.error('Custom shape encryption error:', error);
            showStatus('Custom shape encryption failed. Please try again.', 'error');
        } finally {
            showLoading(false);
            encryptShapeBtn.disabled = false;
            extractShapeBtn.disabled = false;
        }
    }

    async function handleCustomShapeExtraction() {
        if (!uploadedImage) {
            showStatus('Please upload an image first.', 'error');
            return;
        }
        
        // Get mask data from drawing canvas
        const ctx = drawingCanvas.getContext('2d');
        const imageData = ctx.getImageData(0, 0, drawingCanvas.width, drawingCanvas.height);
        const mask = [];
        
        for (let i = 0; i < imageData.data.length; i += 4) {
            mask.push(imageData.data[i + 3] > 0); // Check alpha channel
        }
        
        if (!mask.some(pixel => pixel)) {
            showStatus('Please draw a selection first.', 'error');
            return;
        }
        
        showLoading(true);
        encryptShapeBtn.disabled = true;
        extractShapeBtn.disabled = true;
        
        try {
            const patientName = patientNameInput.value.trim() || 'custom_shape_extracted';
            
            // Create payload with mask data
            const payload = {
                image: uploadedImage.split(',')[1],
                patient_name: patientName,
                custom_mask: mask,
                canvas_width: drawingCanvas.width,
                canvas_height: drawingCanvas.height
            };
            
            const response = await fetch('/extract_custom_shape', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(payload)
            });
            
            const result = await response.json();
            
            if (result.status === 'success') {
                // Show extracted result
                encryptedImage.src = result.extracted_image;
                encryptedImage.style.display = 'block';
                
                // Store for download
                encryptedData = result;
                downloadSection.style.display = 'block';
                
                showStatus('✅ Custom shape extracted successfully! Background removed.', 'success');
                console.log('Extraction details:', result.extracted_region);
            } else {
                showStatus(result.message || 'Custom shape extraction failed.', 'error');
            }
            
        } catch (error) {
            console.error('Custom shape extraction error:', error);
            showStatus('Custom shape extraction failed. Please try again.', 'error');
        } finally {
            showLoading(false);
            encryptShapeBtn.disabled = false;
            extractShapeBtn.disabled = false;
        }
    }

    // YOLO Detection and Encryption Function
    async function handleYoloExtraction() {
        if (!uploadedImage) {
            showStatus('Please upload an image first.', 'error');
            return;
        }

        showLoading(true);
        yoloExtractBtn.disabled = true;

        try {
            const patientName = patientNameInput.value.trim() || 'yolo_extracted';
            
            const payload = {
                image: uploadedImage.split(',')[1],
                patient_name: patientName
            };

            showStatus('YOLO is extracting objects from your image...', 'info');

            const response = await fetch('/yolo_extract', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(payload)
            });

            const data = await response.json();
            
            if (data.status === 'success') {
                // Show extracted result
                encryptedImage.src = data.extracted_image;
                encryptedImage.style.display = 'block';
                
                // Store for download
                encryptedData = data;
                downloadSection.style.display = 'block';
                
                showStatus(`✅ ${data.message}`, 'success');
            } else {
                showStatus(data.message, 'error');
            }
        } catch (error) {
            console.error('YOLO extraction error:', error);
            showStatus('YOLO extraction failed. Please try again.', 'error');
        } finally {
            showLoading(false);
            yoloExtractBtn.disabled = false;
        }
    }

    // YOLO Detection and Encryption Function
    async function handleYoloEncryption() {
    if (!uploadedImage) {
        showStatus('Please upload an image first.', 'error');
        return;
    }

    showLoading(true);
    yoloDetectBtn.disabled = true;

    const patientName = patientNameInput.value.trim() || 'yolo_encrypted';
    
    try {
        showStatus('🧠 YOLO is detecting objects in your image...', 'info');

        const response = await fetch('/yolo_encrypt', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                image: uploadedImage,
                patient_name: patientName
            })
        });

        const data = await response.json();
        
        showLoading(false);
        yoloDetectBtn.disabled = false;
        
        if (data.status === 'success') {
            // Store encrypted data for download
            encryptedData = data;
            
            // Show encrypted result
            encryptedImage.src = data.encrypted_image;
            encryptedImage.style.display = 'block';
            
            // Show download section
            downloadSection.style.display = 'block';
            
            showStatus(`✅ ${data.message} Region: ${data.detected_region.width}×${data.detected_region.height}px`, 'success');
        } else {
            showStatus(data.message, 'error');
        }
    } catch (error) {
        console.error('YOLO encryption error:', error);
        showLoading(false);
        yoloDetectBtn.disabled = false;
        showStatus('YOLO encryption failed. Please try again.', 'error');
    }
}

    // Metrics Functions
    function showMetricsSection() {
        if (metricsSection) {
            metricsSection.style.display = 'block';
        }
    }

    async function handleMetricsCalculation() {
        if (!uploadedImage || !encryptedImage.src.includes('data:image')) {
            showStatus('Please encrypt an image first to calculate metrics.', 'error');
            return;
        }

        // Show loading
        metricsLoading.style.display = 'block';
        metricsResults.style.display = 'none';
        calculateMetricsBtn.disabled = true;

        try {
            const payload = {
                original_image: uploadedImage.split(',')[1], // Remove data:image/png;base64, prefix
                encrypted_image: encryptedImage.src.split(',')[1]
            };

            const response = await fetch('/calculate_metrics', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(payload)
            });

            const result = await response.json();

            if (result.status === 'success') {
                displayMetricsResults(result.metrics, result.visualization);
                showStatus('✅ Metrics calculated successfully!', 'success');
            } else {
                showStatus(result.message || 'Failed to calculate metrics.', 'error');
            }

        } catch (error) {
            console.error('Metrics calculation error:', error);
            showStatus('Metrics calculation failed. Please try again.', 'error');
        } finally {
            metricsLoading.style.display = 'none';
            calculateMetricsBtn.disabled = false;
        }
    }

    function displayMetricsResults(metrics, visualization) {
        // Update overall score
        const overallScore = document.getElementById('overall-score');
        const scoreBar = document.getElementById('score-bar');
        if (overallScore && scoreBar) {
            overallScore.textContent = metrics.overall_score;
            scoreBar.style.width = `${metrics.overall_score}%`;
            
            // Color code the score
            if (metrics.overall_score >= 80) {
                scoreBar.style.background = 'var(--success)';
            } else if (metrics.overall_score >= 60) {
                scoreBar.style.background = 'var(--warning)';
            } else {
                scoreBar.style.background = 'var(--error)';
            }
        }

        // Update entropy metrics
        updateElementText('entropy-original', metrics.entropy.original);
        updateElementText('entropy-encrypted', metrics.entropy.encrypted);
        updateElementText('entropy-improvement', `+${metrics.entropy.improvement}`);

        // Update quality metrics
        updateElementText('psnr-value', `${metrics.quality.psnr} dB`);
        updateElementText('mse-value', metrics.quality.mse);
        updateElementText('ssim-value', metrics.quality.ssim);
        updateElementText('correlation-value', metrics.quality.correlation);

        // Update security metrics
        updateElementText('npcr-value', `${metrics.security.npcr}%`);
        updateElementText('uaci-value', `${metrics.security.uaci}%`);
        updateElementText('uniformity-value', `${metrics.security.histogram_uniformity}%`);

        // Update randomness test
        updateElementText('randomness-score-value', `${metrics.randomness.randomness_score}%`);
        updateElementText('max-deviation-value', metrics.randomness.max_deviation);
        const testResult = metrics.randomness.passes_test ? 'PASS' : 'FAIL';
        const testElement = document.getElementById('randomness-test-result');
        if (testElement) {
            testElement.textContent = testResult;
            testElement.className = metrics.randomness.passes_test ? 'status-good' : 'status-poor';
        }

        // Update visualization
        if (metricsChart && visualization) {
            metricsChart.src = `data:image/png;base64,${visualization}`;
            metricsChart.style.display = 'block';
        }

        // Show results
        metricsResults.style.display = 'block';
    }

    function updateElementText(elementId, value) {
        const element = document.getElementById(elementId);
        if (element) {
            element.textContent = value;
        }
    }

    function downloadMetricsChart() {
        if (metricsChart && metricsChart.src) {
            const link = document.createElement('a');
            link.download = 'encryption_metrics_analysis.png';
            link.href = metricsChart.src;
            link.click();
        }
    }

    // Show metrics section when encryption is successful
    function showMetricsAfterEncryption() {
        showMetricsSection();
    }

    console.log('ImageCrypt Interface initialized successfully! 🚀');
});  // End of DOMContentLoaded