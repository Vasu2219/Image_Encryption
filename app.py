from flask import Flask, render_template, request, jsonify, send_file, session
import os
import cv2
import numpy as np
import base64
from io import BytesIO
from PIL import Image
from werkzeug.utils import secure_filename
import zipfile
import io
import zigzag
from encryption import encrypt_image_rgb
from decryption import decrypt_image_rgb
from partial_encryption import encrypt_partial_image_rgb, decrypt_partial_image_rgb
from preprocessing import pil_to_base64, base64_to_pil
from yolo_detection import detect_objects_yolo, get_bounding_box_from_mask, visualize_detection, encrypt_detected_region, extract_object_only, extract_object_only

app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = 'supersecretkey'  # Needed for session

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/encrypt', methods=['POST'])
def handle_encrypt():
    try:
        data = request.get_json()
        img_b64 = data.get('image')
        patient_name = data.get('patient_name', 'encrypted')
        if not img_b64:
            return jsonify({'status': 'error', 'message': 'No image provided'}), 400
        # Convert base64 to PIL image
        image = base64_to_pil(img_b64, app_logger=app.logger)
        if image is None:
            return jsonify({'status': 'error', 'message': 'Invalid image data'}), 400
        # Key parameters for 2D logistic map
        key_params = (0.2, 0.3, 3.99, 3.98, 0.5, 0.3)
        # Encrypt the image with zig-zag scanning
        encrypted_img, indices, masks, shape, zigzag_shapes = encrypt_image_rgb(image, key_params, app_logger=app.logger)
        # Debug: Log original shapes during encryption
        app.logger.info(f"Encryption - original_shapes: {zigzag_shapes}")
        app.logger.info(f"Encryption - original_shapes types: {[type(s) for s in zigzag_shapes]}")
        app.logger.info(f"Encryption - original_shapes lengths: {[len(s) if hasattr(s, '__len__') else 'N/A' for s in zigzag_shapes]}")
        # Convert to PIL and then to base64
        encrypted_pil = Image.fromarray(encrypted_img.astype(np.uint8))
        encrypted_b64 = pil_to_base64(encrypted_pil)
        # Create zip file in memory
        zip_buffer = BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w') as zipf:
            # Save encrypted image
            img_bytes = BytesIO()
            encrypted_pil.save(img_bytes, format='PNG')
            zipf.writestr('encrypted_image.png', img_bytes.getvalue())
            # Save keys as numpy array
            keys_bytes = BytesIO()
            np.savez(keys_bytes, 
                     r_idx=indices[0], g_idx=indices[1], b_idx=indices[2],
                     r_mask=masks[0], g_mask=masks[1], b_mask=masks[2],
                     shape=shape,
                     r_original_shape=zigzag_shapes[0], g_original_shape=zigzag_shapes[1], b_original_shape=zigzag_shapes[2])
            zipf.writestr('encryption_keys.npz', keys_bytes.getvalue())
        # Convert zip to base64
        zip_buffer.seek(0)
        zip_b64 = base64.b64encode(zip_buffer.getvalue()).decode()
        return jsonify({
            'status': 'success', 
            'encrypted_image': encrypted_b64,
            'zip_file': zip_b64,
            'zip_filename': f'{patient_name}_encrypted_package.zip',
            'message': 'Image encrypted successfully! Download the zip file for decryption.'
        })
    except Exception as e:
        app.logger.error(f"Encryption error: {e}")
        return jsonify({'status': 'error', 'message': f'Encryption failed: {str(e)}'}), 500

@app.route('/decrypt', methods=['POST'])
def handle_decrypt():
    try:
        data = request.get_json()
        zip_b64 = data.get('zip_file')
        if not zip_b64:
            return jsonify({'status': 'error', 'message': 'No zip file provided'}), 400
        # Decode zip file
        zip_data = base64.b64decode(zip_b64)
        zip_buffer = BytesIO(zip_data)
        # Extract contents from the zip
        with zipfile.ZipFile(zip_buffer, 'r') as zipf:
            # Load encrypted image
            with zipf.open('encrypted_image.png') as img_file:
                encrypted_pil = Image.open(img_file).convert('RGB')
                encrypted_img = np.array(encrypted_pil)
            # Load keys
            with zipf.open('encryption_keys.npz') as key_file:
                keys = np.load(key_file)
                indices = (keys['r_idx'], keys['g_idx'], keys['b_idx'])
                masks = (keys['r_mask'], keys['g_mask'], keys['b_mask'])
                shape = tuple(keys['shape'])
                original_shapes = (tuple(keys['r_original_shape']), tuple(keys['g_original_shape']), tuple(keys['b_original_shape']))
        # Decrypt the image
        decrypted_img = decrypt_image_rgb(encrypted_img, indices, masks, shape, original_shapes, app_logger=app.logger)
        decrypted_pil = Image.fromarray(decrypted_img.astype(np.uint8))
        decrypted_b64 = pil_to_base64(decrypted_pil)
        return jsonify({
            'status': 'success',
            'decrypted_image': decrypted_b64,
            'encrypted_image': pil_to_base64(Image.fromarray(encrypted_img.astype(np.uint8))),
            'message': 'Image decrypted successfully!'
        })
    except Exception as e:
        app.logger.error(f"Decryption error: {e}")
        return jsonify({'status': 'error', 'message': f'Decryption failed: {str(e)}'}), 500

@app.route('/decrypt_universal', methods=['POST'])
def handle_universal_decrypt():
    """Universal decryption that handles all encryption types"""
    try:
        data = request.get_json()
        zip_b64 = data.get('zip_file')
        
        if not zip_b64:
            return jsonify({'status': 'error', 'message': 'No zip file provided'}), 400
            
        # Decode zip file
        zip_data = base64.b64decode(zip_b64)
        zip_buffer = BytesIO(zip_data)
        
        # Extract contents from the zip
        with zipfile.ZipFile(zip_buffer, 'r') as zipf:
            file_list = zipf.namelist()
            app.logger.info(f"ZIP contains files: {file_list}")
            
            # Determine encryption type by checking what files exist
            encrypted_img = None
            keys = None
            
            # Try different image file names
            image_files = ['encrypted_image.png', 'encrypted_partial_image.png', 'extracted_object.png', 'extracted_shape.png']
            key_files = ['encryption_keys.npz', 'extraction_keys.npz']
            
            # Find the encrypted image
            for img_file in image_files:
                if img_file in file_list:
                    img_bytes = zipf.read(img_file)
                    encrypted_pil = Image.open(BytesIO(img_bytes)).convert('RGB')
                    encrypted_img = np.array(encrypted_pil)
                    app.logger.info(f"Found encrypted image: {img_file}")
                    break
            
            if encrypted_img is None:
                return jsonify({'status': 'error', 'message': 'No encrypted image found in ZIP file'}), 400
            
            # Find the keys
            for key_file in key_files:
                if key_file in file_list:
                    key_bytes = zipf.read(key_file)
                    keys = np.load(BytesIO(key_bytes))
                    app.logger.info(f"Found keys: {key_file}")
                    break
            
            if keys is None:
                return jsonify({'status': 'error', 'message': 'No encryption keys found in ZIP file'}), 400
                
        # Check what type of encryption this is
        encryption_type = "standard"
        if 'is_yolo_encrypted' in keys.files:
            encryption_type = "yolo"
        elif 'is_yolo_extracted' in keys.files:
            encryption_type = "yolo_extract" 
        elif 'is_custom_shape_encrypted' in keys.files:
            encryption_type = "custom_shape"
        elif 'is_custom_shape_extracted' in keys.files:
            encryption_type = "custom_shape_extract"
        elif 'is_partial_encrypted' in keys.files:
            encryption_type = "partial"
            
        app.logger.info(f"Detected encryption type: {encryption_type}")
        
        # Extract decryption data
        indices = (keys['r_idx'], keys['g_idx'], keys['b_idx'])
        masks = (keys['r_mask'], keys['g_mask'], keys['b_mask'])
        shape = tuple(keys['shape'])
        original_shapes = (tuple(keys['r_original_shape']), tuple(keys['g_original_shape']), tuple(keys['b_original_shape']))
        
        # For extracted objects (YOLO or custom shape), we just decrypt the object directly
        if encryption_type == "yolo_extract" or encryption_type == "custom_shape_extract":
            decrypted_img = decrypt_image_rgb(encrypted_img, indices, masks, shape, original_shapes, app_logger=app.logger)
            decrypted_pil = Image.fromarray(decrypted_img.astype(np.uint8))
            decrypted_b64 = pil_to_base64(decrypted_pil)
            
            return jsonify({
                'status': 'success',
                'decrypted_image': decrypted_b64,
                'encrypted_image': pil_to_base64(Image.fromarray(encrypted_img.astype(np.uint8))),
                'message': f'Extracted object decrypted successfully! (Type: {encryption_type})'
            })
        else:
            # For other types, use standard decryption
            decrypted_img = decrypt_image_rgb(encrypted_img, indices, masks, shape, original_shapes, app_logger=app.logger)
            decrypted_pil = Image.fromarray(decrypted_img.astype(np.uint8))
            decrypted_b64 = pil_to_base64(decrypted_pil)
            
            return jsonify({
                'status': 'success',
                'decrypted_image': decrypted_b64,
                'encrypted_image': pil_to_base64(Image.fromarray(encrypted_img.astype(np.uint8))),
                'message': f'Image decrypted successfully! (Type: {encryption_type})'
            })
        
    except Exception as e:
        app.logger.error(f"Universal decryption error: {e}")
        return jsonify({'status': 'error', 'message': f'Universal decryption failed: {str(e)}'}), 500

@app.route('/encrypt_partial', methods=['POST'])
def handle_partial_encrypt():
    try:
        data = request.get_json()
        img_b64 = data.get('image')
        selection_box = data.get('selection_box')  # {x, y, width, height} in normalized coords (0-1)
        patient_name = data.get('patient_name', 'encrypted_partial')
        
        if not img_b64:
            return jsonify({'status': 'error', 'message': 'No image provided'}), 400
        
        if not selection_box:
            return jsonify({'status': 'error', 'message': 'No selection box provided'}), 400
            
        # Convert base64 to PIL image
        image = base64_to_pil(img_b64, app_logger=app.logger)
        if image is None:
            return jsonify({'status': 'error', 'message': 'Invalid image data'}), 400
            
        # Key parameters for 2D logistic map
        key_params = (0.2, 0.3, 3.99, 3.98, 0.5, 0.3)
        
        # Encrypt only the selected region
        encrypted_img, encryption_data = encrypt_partial_image_rgb(image, selection_box, key_params, app_logger=app.logger)
        
        app.logger.info(f"Partial Encryption - selection_box: {selection_box}")
        app.logger.info(f"Partial Encryption - encryption_data keys: {encryption_data.keys()}")
        
        # Convert to PIL and then to base64
        encrypted_pil = Image.fromarray(encrypted_img.astype(np.uint8))
        encrypted_b64 = pil_to_base64(encrypted_pil)
        
        # Create zip file in memory
        zip_buffer = BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w') as zipf:
            # Save encrypted image
            img_bytes = BytesIO()
            encrypted_pil.save(img_bytes, format='PNG')
            zipf.writestr('encrypted_partial_image.png', img_bytes.getvalue())
            
            # Save encryption data
            keys_bytes = BytesIO()
            np.savez(keys_bytes,
                     r_idx=encryption_data['indices'][0], 
                     g_idx=encryption_data['indices'][1], 
                     b_idx=encryption_data['indices'][2],
                     r_mask=encryption_data['masks'][0], 
                     g_mask=encryption_data['masks'][1], 
                     b_mask=encryption_data['masks'][2],
                     region_shape=encryption_data['region_shape'],
                     selection_box_x=selection_box['x'],
                     selection_box_y=selection_box['y'],
                     selection_box_width=selection_box['width'],
                     selection_box_height=selection_box['height'],
                     image_dimensions=encryption_data['image_dimensions'],
                     r_original_shape=encryption_data['original_shapes'][0],
                     g_original_shape=encryption_data['original_shapes'][1],
                     b_original_shape=encryption_data['original_shapes'][2])
            zipf.writestr('partial_encryption_keys.npz', keys_bytes.getvalue())
        
        # Convert zip to base64
        zip_buffer.seek(0)
        zip_b64 = base64.b64encode(zip_buffer.getvalue()).decode()
        
        return jsonify({
            'status': 'success',
            'encrypted_image': encrypted_b64,
            'zip_file': zip_b64,
            'zip_filename': f'{patient_name}_partial_encrypted_package.zip',
            'message': 'Selected region encrypted successfully! Download the zip file for decryption.'
        })
        
    except Exception as e:
        app.logger.error(f"Partial encryption error: {e}")
        return jsonify({'status': 'error', 'message': f'Partial encryption failed: {str(e)}'}), 500

@app.route('/decrypt_partial', methods=['POST'])
def handle_partial_decrypt():
    try:
        data = request.get_json()
        zip_b64 = data.get('zip_file')
        
        if not zip_b64:
            return jsonify({'status': 'error', 'message': 'No zip file provided'}), 400
            
        # Decode zip file
        zip_data = base64.b64decode(zip_b64)
        zip_buffer = BytesIO(zip_data)
        
        # Extract contents from the zip
        with zipfile.ZipFile(zip_buffer, 'r') as zipf:
            # Load encrypted image
            with zipf.open('encrypted_partial_image.png') as img_file:
                encrypted_pil = Image.open(img_file).convert('RGB')
                encrypted_img = np.array(encrypted_pil)
                
            # Load encryption data
            with zipf.open('partial_encryption_keys.npz') as key_file:
                keys = np.load(key_file)
                
                indices = (keys['r_idx'], keys['g_idx'], keys['b_idx'])
                masks = (keys['r_mask'], keys['g_mask'], keys['b_mask'])
                region_shape = tuple(keys['region_shape'])
                selection_box = {
                    'x': float(keys['selection_box_x']),
                    'y': float(keys['selection_box_y']),
                    'width': float(keys['selection_box_width']),
                    'height': float(keys['selection_box_height'])
                }
                image_dimensions = tuple(keys['image_dimensions'])
                original_shapes = (tuple(keys['r_original_shape']), 
                                 tuple(keys['g_original_shape']), 
                                 tuple(keys['b_original_shape']))
                
                encryption_data = {
                    'indices': indices,
                    'masks': masks,
                    'region_shape': region_shape,
                    'selection_box': selection_box,
                    'image_dimensions': image_dimensions,
                    'original_shapes': original_shapes
                }
        
        # Decrypt the selected region
        decrypted_img = decrypt_partial_image_rgb(encrypted_img, encryption_data, app_logger=app.logger)
        
        decrypted_pil = Image.fromarray(decrypted_img.astype(np.uint8))
        decrypted_b64 = pil_to_base64(decrypted_pil)
        
        return jsonify({
            'status': 'success',
            'decrypted_image': decrypted_b64,
            'encrypted_image': pil_to_base64(Image.fromarray(encrypted_img.astype(np.uint8))),
            'message': 'Selected region decrypted successfully!'
        })
        
    except Exception as e:
        app.logger.error(f"Partial decryption error: {e}")
        return jsonify({'status': 'error', 'message': f'Partial decryption failed: {str(e)}'}), 500

@app.route('/yolo_detect', methods=['POST'])
def handle_yolo_detection():
    """Use YOLO to detect objects and return preview"""
    try:
        data = request.get_json()
        img_b64 = data.get('image')
        
        if not img_b64:
            return jsonify({'status': 'error', 'message': 'No image provided'}), 400
            
        # Convert base64 to PIL image
        image = base64_to_pil(img_b64, app_logger=app.logger)
        if image is None:
            return jsonify({'status': 'error', 'message': 'Invalid image data'}), 400
            
        app.logger.info("Starting YOLO object detection...")
        
        # Use YOLO to detect objects
        mask = detect_objects_yolo(image, confidence=0.3, app_logger=app.logger)
        
        # Get bounding box
        bbox = get_bounding_box_from_mask(mask)
        
        if bbox is None:
            return jsonify({'status': 'error', 'message': 'No objects detected by YOLO'}), 400
            
        # Create visualization
        preview_image = visualize_detection(image, mask)
        preview_b64 = pil_to_base64(preview_image)
        
        return jsonify({
            'status': 'success',
            'preview_image': preview_b64,
            'detected_region': bbox,
            'message': f'YOLO detected object! Size: {bbox["width"]}×{bbox["height"]} pixels'
        })
        
    except Exception as e:
        app.logger.error(f"YOLO detection error: {e}")
        return jsonify({'status': 'error', 'message': f'YOLO detection failed: {str(e)}'}), 500

@app.route('/yolo_encrypt', methods=['POST'])
def handle_yolo_encrypt():
    """Encrypt the YOLO-detected object region"""
    try:
        data = request.get_json()
        img_b64 = data.get('image')
        patient_name = data.get('patient_name', 'yolo_encrypted')
        
        if not img_b64:
            return jsonify({'status': 'error', 'message': 'No image provided'}), 400
            
        # Convert base64 to PIL image
        image = base64_to_pil(img_b64, app_logger=app.logger)
        if image is None:
            return jsonify({'status': 'error', 'message': 'Invalid image data'}), 400
            
        app.logger.info("Starting YOLO object detection and encryption...")
        
        # Detect objects with YOLO
        mask = detect_objects_yolo(image, confidence=0.3, app_logger=app.logger)
        
        if not np.any(mask):
            return jsonify({'status': 'error', 'message': 'No objects detected by YOLO for encryption'}), 400
        
        # Key parameters for encryption
        key_params = (0.2, 0.3, 3.99, 3.98, 0.5, 0.3)
        
        # Encrypt the detected region
        encrypted_img, bbox, indices, masks_enc, shape, zigzag_shapes = encrypt_detected_region(
            image, mask, key_params, app_logger=app.logger
        )
        
        if bbox is None:
            return jsonify({'status': 'error', 'message': 'Failed to encrypt detected region'}), 400
        
        # Convert result to base64
        encrypted_pil = Image.fromarray(encrypted_img.astype(np.uint8))
        encrypted_b64 = pil_to_base64(encrypted_pil)
        
        # Create zip package
        zip_buffer = BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w') as zipf:
            # Save encrypted image
            img_bytes = BytesIO()
            encrypted_pil.save(img_bytes, format='PNG')
            zipf.writestr('encrypted_image.png', img_bytes.getvalue())
            
            # Save encryption keys and detection info
            keys_bytes = BytesIO()
            np.savez(keys_bytes,
                     is_yolo_encrypted=True,
                     detected_region=np.array([bbox['x'], bbox['y'], bbox['width'], bbox['height']]),
                     r_idx=indices[0], g_idx=indices[1], b_idx=indices[2],
                     r_mask=masks_enc[0], g_mask=masks_enc[1], b_mask=masks_enc[2],
                     shape=shape,
                     r_original_shape=zigzag_shapes[0], 
                     g_original_shape=zigzag_shapes[1], 
                     b_original_shape=zigzag_shapes[2])
            zipf.writestr('encryption_keys.npz', keys_bytes.getvalue())
        
        zip_buffer.seek(0)
        zip_b64 = base64.b64encode(zip_buffer.getvalue()).decode()
        
        return jsonify({
            'status': 'success',
            'encrypted_image': encrypted_b64,
            'zip_file': zip_b64,
            'zip_filename': f'{patient_name}_yolo_encrypted_package.zip',
            'detected_region': bbox,
            'message': 'YOLO detected and encrypted object successfully!'
        })
        
    except Exception as e:
        app.logger.error(f"YOLO encryption error: {e}")
        return jsonify({'status': 'error', 'message': f'YOLO encryption failed: {str(e)}'}), 500

@app.route('/encrypt_custom_shape', methods=['POST'])
def handle_custom_shape_encrypt():
    """Encrypt a custom drawn shape region"""
    try:
        data = request.get_json()
        img_b64 = data.get('image')
        patient_name = data.get('patient_name', 'custom_shape_encrypted')
        custom_mask = data.get('custom_mask', [])
        canvas_width = data.get('canvas_width')
        canvas_height = data.get('canvas_height')
        
        if not img_b64:
            return jsonify({'status': 'error', 'message': 'No image provided'}), 400
            
        if not custom_mask:
            return jsonify({'status': 'error', 'message': 'No selection mask provided'}), 400
            
        # Convert base64 to PIL image
        image = base64_to_pil(img_b64, app_logger=app.logger)
        if image is None:
            return jsonify({'status': 'error', 'message': 'Invalid image data'}), 400
            
        app.logger.info("Starting custom shape encryption...")
        
        # Convert image to numpy array
        img_array = np.array(image)
        
        # Resize mask to match image dimensions
        mask_array = np.array(custom_mask, dtype=bool).reshape(canvas_height, canvas_width)
        
        # Resize mask to image size if different
        if mask_array.shape != img_array.shape[:2]:
            from PIL import Image as PILImage
            mask_img = PILImage.fromarray(mask_array.astype(np.uint8) * 255)
            mask_img = mask_img.resize((img_array.shape[1], img_array.shape[0]))
            mask_array = np.array(mask_img) > 128
        
        # Get bounding box of the mask for encryption
        if not np.any(mask_array):
            return jsonify({'status': 'error', 'message': 'No valid selection found'}), 400
            
        coords = np.column_stack(np.where(mask_array))
        y_min, x_min = coords.min(axis=0)
        y_max, x_max = coords.max(axis=0)
        
        # Extract region to encrypt
        region_to_encrypt = img_array[y_min:y_max+1, x_min:x_max+1]
        region_mask = mask_array[y_min:y_max+1, x_min:x_max+1]
        
        # Key parameters for encryption
        key_params = (0.2, 0.3, 3.99, 3.98, 0.5, 0.3)
        
        # Encrypt the region
        encrypted_region, indices, masks_enc, shape, zigzag_shapes = encrypt_image_rgb(
            Image.fromarray(region_to_encrypt), key_params, app_logger=app.logger
        )
        
        # Apply mask to only encrypt selected pixels
        result_img = img_array.copy()
        for i in range(region_to_encrypt.shape[0]):
            for j in range(region_to_encrypt.shape[1]):
                if region_mask[i, j]:  # Only replace pixels that were selected
                    result_img[y_min + i, x_min + j] = encrypted_region[i, j]
        
        # Convert result to base64
        encrypted_pil = Image.fromarray(result_img.astype(np.uint8))
        encrypted_b64 = pil_to_base64(encrypted_pil)
        
        # Create zip package
        zip_buffer = BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w') as zipf:
            # Save encrypted image
            img_bytes = BytesIO()
            encrypted_pil.save(img_bytes, format='PNG')
            zipf.writestr('encrypted_image.png', img_bytes.getvalue())
            
            # Save encryption keys and shape info
            keys_bytes = BytesIO()
            np.savez(keys_bytes,
                     is_custom_shape_encrypted=True,
                     region_bounds=np.array([x_min, y_min, x_max - x_min + 1, y_max - y_min + 1]),
                     custom_mask=mask_array.astype(np.uint8),
                     r_idx=indices[0], g_idx=indices[1], b_idx=indices[2],
                     r_mask=masks_enc[0], g_mask=masks_enc[1], b_mask=masks_enc[2],
                     shape=shape,
                     r_original_shape=zigzag_shapes[0], 
                     g_original_shape=zigzag_shapes[1], 
                     b_original_shape=zigzag_shapes[2])
            zipf.writestr('encryption_keys.npz', keys_bytes.getvalue())
        
        zip_buffer.seek(0)
        zip_b64 = base64.b64encode(zip_buffer.getvalue()).decode()
        
        selected_pixels = np.sum(mask_array)
        total_pixels = mask_array.shape[0] * mask_array.shape[1]
        percentage = (selected_pixels / total_pixels) * 100
        
        return jsonify({
            'status': 'success',
            'encrypted_image': encrypted_b64,
            'zip_file': zip_b64,
            'zip_filename': f'{patient_name}_custom_shape_encrypted_package.zip',
            'message': f'Custom shape encrypted successfully! {selected_pixels} pixels ({percentage:.1f}%) encrypted.'
        })
        
    except Exception as e:
        app.logger.error(f"Custom shape encryption error: {e}")
        return jsonify({'status': 'error', 'message': f'Custom shape encryption failed: {str(e)}'}), 500

@app.route('/yolo_extract', methods=['POST'])
def handle_yolo_extract():
    """Extract and encrypt only the YOLO-detected object, removing background"""
    try:
        data = request.get_json()
        img_b64 = data.get('image')
        patient_name = data.get('patient_name', 'yolo_extracted')
        
        if not img_b64:
            return jsonify({'status': 'error', 'message': 'No image provided'}), 400
            
        # Convert base64 to PIL image
        image = base64_to_pil(img_b64, app_logger=app.logger)
        if image is None:
            return jsonify({'status': 'error', 'message': 'Invalid image data'}), 400
            
        app.logger.info("Starting YOLO object extraction...")
        
        # Detect objects with YOLO
        mask = detect_objects_yolo(image, confidence=0.3, app_logger=app.logger)
        
        if not np.any(mask):
            return jsonify({'status': 'error', 'message': 'No objects detected by YOLO for extraction'}), 400
        
        # Key parameters for encryption
        key_params = (0.2, 0.3, 3.99, 3.98, 0.5, 0.3)
        
        # Extract only the object (remove background)
        extracted_object, bbox, indices, masks_enc, shape, zigzag_shapes = extract_object_only(
            image, mask, key_params, app_logger=app.logger
        )
        
        if extracted_object is None or bbox is None:
            return jsonify({'status': 'error', 'message': 'Failed to extract object'}), 400
        
        # Convert result to base64
        extracted_pil = Image.fromarray(extracted_object.astype(np.uint8))
        extracted_b64 = pil_to_base64(extracted_pil)
        
        # Create zip package
        zip_buffer = BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w') as zipf:
            # Save extracted/encrypted object
            img_bytes = BytesIO()
            extracted_pil.save(img_bytes, format='PNG')
            zipf.writestr('extracted_object.png', img_bytes.getvalue())
            
            # Save encryption keys and extraction info
            keys_bytes = BytesIO()
            np.savez(keys_bytes,
                     is_yolo_extracted=True,
                     extracted_region=np.array([bbox['x'], bbox['y'], bbox['width'], bbox['height']]),
                     r_idx=indices[0], g_idx=indices[1], b_idx=indices[2],
                     r_mask=masks_enc[0], g_mask=masks_enc[1], b_mask=masks_enc[2],
                     shape=shape,
                     r_original_shape=zigzag_shapes[0], 
                     g_original_shape=zigzag_shapes[1], 
                     b_original_shape=zigzag_shapes[2])
            zipf.writestr('encryption_keys.npz', keys_bytes.getvalue())
        
        zip_buffer.seek(0)
        zip_b64 = base64.b64encode(zip_buffer.getvalue()).decode()
        
        return jsonify({
            'status': 'success',
            'extracted_image': extracted_b64,
            'zip_file': zip_b64,
            'zip_filename': f'{patient_name}_yolo_extracted_package.zip',
            'extracted_region': bbox,
            'message': f'Object extracted successfully! Size: {bbox["width"]}×{bbox["height"]} pixels (background removed)'
        })
        
    except Exception as e:
        app.logger.error(f"YOLO extraction error: {e}")
        return jsonify({'status': 'error', 'message': f'YOLO extraction failed: {str(e)}'}), 500

@app.route('/extract_custom_shape', methods=['POST'])
def handle_custom_shape_extract():
    """Extract and encrypt only the custom drawn shape, removing background"""
    try:
        data = request.get_json()
        img_b64 = data.get('image')
        patient_name = data.get('patient_name', 'custom_shape_extracted')
        custom_mask = data.get('custom_mask', [])
        canvas_width = data.get('canvas_width')
        canvas_height = data.get('canvas_height')
        
        if not img_b64:
            return jsonify({'status': 'error', 'message': 'No image provided'}), 400
            
        if not custom_mask:
            return jsonify({'status': 'error', 'message': 'No selection mask provided'}), 400
            
        # Convert base64 to PIL image
        image = base64_to_pil(img_b64, app_logger=app.logger)
        if image is None:
            return jsonify({'status': 'error', 'message': 'Invalid image data'}), 400
            
        app.logger.info("Starting custom shape extraction...")
        
        # Convert image to numpy array
        img_array = np.array(image)
        
        # Resize mask to match image dimensions
        mask_array = np.array(custom_mask, dtype=bool).reshape(canvas_height, canvas_width)
        
        # Resize mask to image size if different
        if mask_array.shape != img_array.shape[:2]:
            from PIL import Image as PILImage
            mask_img = PILImage.fromarray(mask_array.astype(np.uint8) * 255)
            mask_img = mask_img.resize((img_array.shape[1], img_array.shape[0]))
            mask_array = np.array(mask_img) > 128
        
        # Check if we have a valid selection
        if not np.any(mask_array):
            return jsonify({'status': 'error', 'message': 'No valid selection found'}), 400
        
        # Key parameters for encryption
        key_params = (0.2, 0.3, 3.99, 3.98, 0.5, 0.3)
        
        # Import the extraction function
        from yolo_detection import extract_custom_shape_only
        
        # Extract only the custom shape (remove background)
        extracted_shape, bbox, indices, masks_enc, shape, zigzag_shapes = extract_custom_shape_only(
            image, mask_array, key_params, app_logger=app.logger
        )
        
        if extracted_shape is None or bbox is None:
            return jsonify({'status': 'error', 'message': 'Failed to extract custom shape'}), 400
        
        # Convert result to base64
        extracted_pil = Image.fromarray(extracted_shape.astype(np.uint8))
        extracted_b64 = pil_to_base64(extracted_pil)
        
        # Create zip package
        zip_buffer = BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w') as zipf:
            # Save extracted/encrypted shape
            img_bytes = BytesIO()
            extracted_pil.save(img_bytes, format='PNG')
            zipf.writestr('extracted_shape.png', img_bytes.getvalue())
            
            # Save encryption keys and extraction info
            keys_bytes = BytesIO()
            np.savez(keys_bytes,
                     is_custom_shape_extracted=True,
                     extracted_region=np.array([bbox['x'], bbox['y'], bbox['width'], bbox['height']]),
                     custom_mask=mask_array.astype(np.uint8),
                     r_idx=indices[0], g_idx=indices[1], b_idx=indices[2],
                     r_mask=masks_enc[0], g_mask=masks_enc[1], b_mask=masks_enc[2],
                     shape=shape,
                     r_original_shape=zigzag_shapes[0], 
                     g_original_shape=zigzag_shapes[1], 
                     b_original_shape=zigzag_shapes[2])
            zipf.writestr('encryption_keys.npz', keys_bytes.getvalue())
        
        zip_buffer.seek(0)
        zip_b64 = base64.b64encode(zip_buffer.getvalue()).decode()
        
        selected_pixels = np.sum(mask_array)
        
        return jsonify({
            'status': 'success',
            'extracted_image': extracted_b64,
            'zip_file': zip_b64,
            'zip_filename': f'{patient_name}_custom_shape_extracted_package.zip',
            'extracted_region': bbox,
            'message': f'Custom shape extracted successfully! Size: {bbox["width"]}×{bbox["height"]} pixels (background removed), {selected_pixels} pixels extracted.'
        })
        
    except Exception as e:
        app.logger.error(f"Custom shape extraction error: {e}")
        return jsonify({'status': 'error', 'message': f'Custom shape extraction failed: {str(e)}'}), 500

@app.route('/calculate_metrics', methods=['POST'])
def calculate_metrics():
    """Calculate and return encryption quality metrics"""
    try:
        data = request.get_json()
        original_img_b64 = data.get('original_image')
        encrypted_img_b64 = data.get('encrypted_image')
        
        if not original_img_b64 or not encrypted_img_b64:
            return jsonify({'status': 'error', 'message': 'Both original and encrypted images required'}), 400
        
        # Convert base64 images to PIL
        original_image = base64_to_pil(original_img_b64, app_logger=app.logger)
        encrypted_image = base64_to_pil(encrypted_img_b64, app_logger=app.logger)
        
        if original_image is None or encrypted_image is None:
            return jsonify({'status': 'error', 'message': 'Invalid image data'}), 400
        
        # Convert to numpy arrays
        original_array = np.array(original_image)
        encrypted_array = np.array(encrypted_image)
        
        # Import metrics functions
        from metrics import calculate_encryption_metrics, generate_metrics_visualizations
        
        # Calculate metrics
        app.logger.info("Calculating encryption quality metrics...")
        metrics = calculate_encryption_metrics(original_array, encrypted_array)
        
        # Generate visualizations
        app.logger.info("Generating metrics visualizations...")
        plot_data = generate_metrics_visualizations(original_array, encrypted_array, metrics)
        
        # Format metrics for display (convert numpy types to Python native types)
        formatted_metrics = {
            'entropy': {
                'original': round(float(metrics['original_entropy']), 3),
                'encrypted': round(float(metrics['encrypted_entropy']), 3),
                'improvement': round(float(metrics['encrypted_entropy'] - metrics['original_entropy']), 3)
            },
            'quality': {
                'psnr': round(float(metrics['psnr']), 2),
                'mse': round(float(metrics['mse']), 2),
                'ssim': round(float(metrics['ssim']), 4),
                'correlation': round(float(metrics['correlation']), 6)
            },
            'security': {
                'npcr': round(float(metrics['npcr']), 2),
                'uaci': round(float(metrics['uaci']), 2),
                'histogram_uniformity': round(float(metrics['histogram_uniformity']), 2)
            },
            'randomness': {
                'randomness_score': round(float(metrics['randomness_score']), 2),
                'max_deviation': round(float(metrics['max_deviation']), 4),
                'passes_test': bool(metrics['passes_randomness_test'])  # Convert numpy bool to Python bool
            },
            'overall_score': float(calculate_overall_score(metrics))
        }
        
        return jsonify({
            'status': 'success',
            'metrics': formatted_metrics,
            'visualization': plot_data,
            'message': 'Metrics calculated successfully!'
        })
        
    except Exception as e:
        app.logger.error(f"Metrics calculation error: {e}")
        return jsonify({'status': 'error', 'message': f'Metrics calculation failed: {str(e)}'}), 500

def calculate_overall_score(metrics):
    """Calculate an overall encryption quality score"""
    score = 0.0
    
    # Entropy score (higher is better, max 7.999)
    entropy_score = min(float(metrics['encrypted_entropy']) / 8.0 * 25, 25)
    score += entropy_score
    
    # Correlation score (lower absolute value is better)
    correlation_score = max(0, 25 - abs(float(metrics['correlation'])) * 250)
    score += correlation_score
    
    # NPCR score (higher is better, ideal > 99%)
    npcr_score = min(float(metrics['npcr']) / 99.0 * 25, 25)
    score += npcr_score
    
    # UACI score (ideal range 30-36%)
    uaci_ideal = 33.0
    uaci_diff = abs(float(metrics['uaci']) - uaci_ideal)
    uaci_score = max(0, 25 - uaci_diff * 2)
    score += uaci_score
    
    return round(float(score), 1)

if __name__ == '__main__':
    app.run(debug=True) 