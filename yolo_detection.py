import cv2
import numpy as np
from PIL import Image
import torch

def detect_objects_yolo(image, confidence=0.5, app_logger=None):
    """
    Use YOLO to detect objects in medical images.
    Returns mask of the detected objects.
    """
    try:
        # Try to import ultralytics YOLO
        from ultralytics import YOLO
    except ImportError:
        if app_logger:
            app_logger.warning("Ultralytics YOLO not available, falling back to simple detection")
        return detect_objects_simple(image, app_logger)
    
    try:
        # Load YOLOv8 model (will download automatically on first use)
        model = YOLO('yolov8n.pt')  # nano model for speed
        
        # Convert PIL to numpy array if needed
        if isinstance(image, Image.Image):
            img_array = np.array(image)
        else:
            img_array = image
        
        # Run YOLO detection with lower confidence for medical images
        results = model(img_array, conf=confidence, verbose=False)
        
        # Create mask from detections
        mask = np.zeros(img_array.shape[:2], dtype=bool)
        objects_detected = False
        
        for result in results:
            if result.boxes is not None and len(result.boxes) > 0:
                # Get bounding boxes
                boxes = result.boxes.xyxy.cpu().numpy()
                
                for box in boxes:
                    x1, y1, x2, y2 = map(int, box)
                    # Fill the bounding box area in the mask
                    mask[y1:y2, x1:x2] = True
                    objects_detected = True
        
        # If YOLO didn't detect anything, fall back to simple detection
        if not objects_detected:
            if app_logger:
                app_logger.info("YOLO found no objects, falling back to enhanced detection")
            return detect_objects_simple(image, app_logger)
        
        if app_logger:
            detected_pixels = np.sum(mask)
            app_logger.info(f"YOLO detected {detected_pixels} pixels as objects")
        
        return mask
        
    except Exception as e:
        if app_logger:
            app_logger.error(f"YOLO detection failed: {e}")
        # Fallback to simple detection
        return detect_objects_simple(image, app_logger)

def detect_objects_simple(image, app_logger=None):
    """
    Enhanced object detection for medical images using multiple techniques
    """
    try:
        # Convert PIL to numpy array if needed
        if isinstance(image, Image.Image):
            img_array = np.array(image)
        else:
            img_array = image
        
        # Convert to grayscale
        if len(img_array.shape) == 3:
            gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
        else:
            gray = img_array
        
        # Method 1: Otsu thresholding
        _, binary1 = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Method 2: Adaptive thresholding (good for medical images)
        binary2 = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
        
        # Method 3: Edge detection + morphology
        edges = cv2.Canny(gray, 50, 150)
        kernel = np.ones((3, 3), np.uint8)
        binary3 = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2)
        
        # Combine all methods
        combined = cv2.bitwise_or(cv2.bitwise_or(binary1, binary2), binary3)
        
        # Remove small noise
        kernel = np.ones((5, 5), np.uint8)
        combined = cv2.morphologyEx(combined, cv2.MORPH_OPEN, kernel, iterations=1)
        combined = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, kernel, iterations=2)
        
        # Find contours
        contours, _ = cv2.findContours(combined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Create mask
        mask = np.zeros(gray.shape, dtype=bool)
        
        if contours:
            # Filter contours by area and create mask
            min_area = gray.shape[0] * gray.shape[1] * 0.005  # Lowered to 0.5% for medical images
            significant_contours = [c for c in contours if cv2.contourArea(c) > min_area]
            
            if significant_contours:
                # Create mask from all significant contours
                temp_mask = np.zeros(gray.shape, dtype=np.uint8)
                cv2.drawContours(temp_mask, significant_contours, -1, 255, -1)
                mask = temp_mask > 0
            else:
                # If no significant contours, use the largest one
                largest_contour = max(contours, key=cv2.contourArea)
                temp_mask = np.zeros(gray.shape, dtype=np.uint8)
                cv2.drawContours(temp_mask, [largest_contour], -1, 255, -1)
                mask = temp_mask > 0
        
        # If still no objects detected, try a more aggressive approach
        if not np.any(mask):
            # Use histogram-based thresholding
            hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
            # Find peaks in histogram to determine foreground/background
            threshold = np.argmax(hist[50:200]) + 50  # Look for peaks in middle range
            _, binary_hist = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY)
            
            contours, _ = cv2.findContours(binary_hist, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                # Take any reasonable sized contour
                min_area = gray.shape[0] * gray.shape[1] * 0.001  # Very low threshold
                for contour in contours:
                    if cv2.contourArea(contour) > min_area:
                        temp_mask = np.zeros(gray.shape, dtype=np.uint8)
                        cv2.drawContours(temp_mask, [contour], -1, 255, -1)
                        mask = temp_mask > 0
                        break
        
        if app_logger:
            detected_pixels = np.sum(mask)
            total_pixels = mask.shape[0] * mask.shape[1]
            percentage = (detected_pixels / total_pixels) * 100
            app_logger.info(f"Enhanced detection found {detected_pixels} pixels ({percentage:.1f}%) as objects")
        
        return mask
        
    except Exception as e:
        if app_logger:
            app_logger.error(f"Enhanced detection failed: {e}")
        # Return empty mask as last resort
        return np.zeros(image.shape[:2], dtype=bool)

def get_bounding_box_from_mask(mask):
    """
    Get the bounding box coordinates from a segmentation mask
    """
    if not np.any(mask):
        return None
    
    # Find the coordinates where mask is True
    coords = np.column_stack(np.where(mask))
    
    if len(coords) == 0:
        return None
    
    # Get bounding box (y, x format from np.where)
    y_min, x_min = coords.min(axis=0)
    y_max, x_max = coords.max(axis=0)
    
    return {
        'x': int(x_min),
        'y': int(y_min), 
        'width': int(x_max - x_min + 1),
        'height': int(y_max - y_min + 1)
    }

def visualize_detection(image, mask):
    """
    Create a visualization of the detection result with red overlay
    """
    if isinstance(image, Image.Image):
        img = np.array(image)
    else:
        img = image.copy()
    
    # Create red overlay for detected regions
    overlay = img.copy()
    if len(img.shape) == 3:
        overlay[mask] = [255, 0, 0]  # Red overlay
    else:
        overlay[mask] = 255
    
    # Blend with original (70% original, 30% overlay)
    if len(img.shape) == 3:
        result = cv2.addWeighted(img, 0.7, overlay, 0.3, 0)
    else:
        result = cv2.addWeighted(img, 0.7, overlay, 0.3, 0)
    
    return Image.fromarray(result)

def encrypt_detected_region(image, mask, key_params, app_logger=None):
    """
    Encrypt only the detected region of the image
    """
    if isinstance(image, Image.Image):
        img_array = np.array(image)
    else:
        img_array = image.copy()
    
    # Get bounding box of the mask
    bbox = get_bounding_box_from_mask(mask)
    
    if bbox is None:
        if app_logger:
            app_logger.warning("No objects detected for encryption")
        return img_array, None, None, None, None
    
    # Extract the region to encrypt
    x, y, width, height = bbox['x'], bbox['y'], bbox['width'], bbox['height']
    region_to_encrypt = img_array[y:y+height, x:x+width]
    
    # Import encryption function
    from encryption import encrypt_image_rgb
    
    # Encrypt the region
    encrypted_region, indices, masks, shape, zigzag_shapes = encrypt_image_rgb(
        Image.fromarray(region_to_encrypt), key_params, app_logger
    )
    
    # Put encrypted region back into the image
    result_img = img_array.copy()
    result_img[y:y+height, x:x+width] = encrypted_region
    
    return result_img, bbox, indices, masks, shape, zigzag_shapes

def extract_object_only(image, mask, key_params, app_logger=None):
    """
    Extract only the detected object and encrypt it, removing background completely
    """
    if isinstance(image, Image.Image):
        img_array = np.array(image)
    else:
        img_array = image.copy()
    
    if not np.any(mask):
        if app_logger:
            app_logger.warning("No objects detected for extraction")
        return None, None, None, None, None, None
    
    # Create object-only image (transparent background)
    if len(img_array.shape) == 3:
        # Add alpha channel for transparency
        object_img = np.zeros((img_array.shape[0], img_array.shape[1], 4), dtype=np.uint8)
        object_img[:, :, :3] = img_array  # Copy RGB
        object_img[:, :, 3] = mask.astype(np.uint8) * 255  # Set alpha based on mask
    else:
        object_img = img_array * mask.astype(np.uint8)
    
    # Get tight bounding box around the object
    coords = np.column_stack(np.where(mask))
    if len(coords) == 0:
        return None, None, None, None, None, None
    
    y_min, x_min = coords.min(axis=0)
    y_max, x_max = coords.max(axis=0)
    
    # Crop to object bounds
    if len(object_img.shape) == 3:
        cropped_object = object_img[y_min:y_max+1, x_min:x_max+1]
    else:
        cropped_object = object_img[y_min:y_max+1, x_min:x_max+1]
    
    # Convert to PIL for encryption
    if len(cropped_object.shape) == 3 and cropped_object.shape[2] == 4:
        # Remove alpha channel for encryption, keep only RGB
        cropped_rgb = cropped_object[:, :, :3]
    else:
        cropped_rgb = cropped_object
    
    # Import encryption function
    from encryption import encrypt_image_rgb
    
    # Encrypt the extracted object
    encrypted_object, indices, masks_enc, shape, zigzag_shapes = encrypt_image_rgb(
        Image.fromarray(cropped_rgb), key_params, app_logger
    )
    
    bbox = {
        'x': int(x_min),
        'y': int(y_min),
        'width': int(x_max - x_min + 1), 
        'height': int(y_max - y_min + 1)
    }
    
    if app_logger:
        app_logger.info(f"Extracted object size: {bbox['width']}×{bbox['height']} pixels")
    
    return encrypted_object, bbox, indices, masks_enc, shape, zigzag_shapes

def extract_object_only(image, mask, key_params, app_logger=None):
    """
    Extract and encrypt only the detected object, removing background completely
    """
    if isinstance(image, Image.Image):
        img_array = np.array(image)
    else:
        img_array = image.copy()
    
    if not np.any(mask):
        if app_logger:
            app_logger.warning("No objects detected for extraction")
        return None, None, None, None, None, None
    
    # Create object-only image with transparent background
    # Apply mask to extract only the object pixels
    object_pixels = img_array.copy()
    
    # Create alpha channel based on mask
    if len(img_array.shape) == 3:
        # Add alpha channel for transparency
        object_with_alpha = np.zeros((img_array.shape[0], img_array.shape[1], 4), dtype=np.uint8)
        object_with_alpha[:, :, :3] = img_array  # Copy RGB channels
        object_with_alpha[:, :, 3] = mask.astype(np.uint8) * 255  # Alpha channel from mask
    else:
        object_with_alpha = object_pixels
    
    # Get bounding box to crop to object size
    coords = np.column_stack(np.where(mask))
    y_min, x_min = coords.min(axis=0)
    y_max, x_max = coords.max(axis=0)
    
    # Extract just the object region
    object_region = object_pixels[y_min:y_max+1, x_min:x_max+1]
    object_mask = mask[y_min:y_max+1, x_min:x_max+1]
    
    # Apply mask to object region (set non-object pixels to black or transparent)
    if len(object_region.shape) == 3:
        for i in range(3):  # RGB channels
            object_region[:, :, i] = object_region[:, :, i] * object_mask
    else:
        object_region = object_region * object_mask
    
    # Import encryption function
    from encryption import encrypt_image_rgb
    
    # Encrypt the extracted object
    encrypted_object, indices, masks_enc, shape, zigzag_shapes = encrypt_image_rgb(
        Image.fromarray(object_region), key_params, app_logger
    )
    
    # Create final result with only encrypted object (no background)
    bbox = {
        'x': int(x_min),
        'y': int(y_min),
        'width': int(x_max - x_min + 1),
        'height': int(y_max - y_min + 1)
    }
    
    if app_logger:
        object_pixels_count = np.sum(object_mask)
        total_pixels = object_mask.shape[0] * object_mask.shape[1]
        app_logger.info(f"Extracted object: {object_pixels_count}/{total_pixels} pixels ({100*object_pixels_count/total_pixels:.1f}%)")
    
    return encrypted_object, bbox, indices, masks_enc, shape, zigzag_shapes


def extract_custom_shape_only(image, custom_mask, key_params, app_logger=None):
    """
    Extract and encrypt only the custom drawn shape, removing background completely
    Similar to YOLO extraction but uses custom drawn mask instead of YOLO detection
    """
    if isinstance(image, Image.Image):
        img_array = np.array(image)
    else:
        img_array = image.copy()
    
    if not np.any(custom_mask):
        if app_logger:
            app_logger.warning("No custom shape area detected for extraction")
        return None, None, None, None, None, None
    
    # Convert custom_mask to proper format and fill the interior
    import cv2
    mask_uint8 = custom_mask.astype(np.uint8) * 255
    
    # Find contours in the drawn shape
    contours, _ = cv2.findContours(mask_uint8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    # Create filled mask by drawing filled contours
    filled_mask = np.zeros_like(mask_uint8)
    if contours:
        # Fill all contours (interior areas)
        cv2.drawContours(filled_mask, contours, -1, 255, -1)  # -1 means fill
        custom_mask = filled_mask > 0  # Convert back to boolean
    
    if app_logger:
        filled_pixels = np.sum(custom_mask)
        total_pixels = custom_mask.shape[0] * custom_mask.shape[1]
        app_logger.info(f"Filled shape area: {filled_pixels}/{total_pixels} pixels ({100*filled_pixels/total_pixels:.1f}%)")
    
    # Get bounding box to crop to shape size
    coords = np.column_stack(np.where(custom_mask))
    y_min, x_min = coords.min(axis=0)
    y_max, x_max = coords.max(axis=0)
    
    # Extract just the shape region
    shape_region = img_array[y_min:y_max+1, x_min:x_max+1]
    shape_mask = custom_mask[y_min:y_max+1, x_min:x_max+1]
    
    # Apply mask to shape region (set non-shape pixels to black/transparent)
    if len(shape_region.shape) == 3:
        for i in range(3):  # RGB channels
            shape_region[:, :, i] = shape_region[:, :, i] * shape_mask
    else:
        shape_region = shape_region * shape_mask
    
    # Import encryption function
    from encryption import encrypt_image_rgb
    
    # Encrypt the extracted shape
    encrypted_shape, indices, masks_enc, shape, zigzag_shapes = encrypt_image_rgb(
        Image.fromarray(shape_region), key_params, app_logger
    )
    
    # Create final result with only encrypted shape (no background)
    bbox = {
        'x': int(x_min),
        'y': int(y_min),
        'width': int(x_max - x_min + 1),
        'height': int(y_max - y_min + 1)
    }
    
    if app_logger:
        shape_pixels_count = np.sum(shape_mask)
        total_pixels = shape_mask.shape[0] * shape_mask.shape[1]
        app_logger.info(f"Extracted custom shape: {shape_pixels_count}/{total_pixels} pixels ({100*shape_pixels_count/total_pixels:.1f}%)")
    
    return encrypted_shape, bbox, indices, masks_enc, shape, zigzag_shapes