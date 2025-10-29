import numpy as np
from PIL import Image
import zigzag
from encryption import encrypt_channel
from decryption import decrypt_channel

def encrypt_partial_image_rgb(image, selection_box, key_params, app_logger=None):
    """
    Encrypt only the selected region of an RGB image.
    
    Args:
        image: PIL Image object
        selection_box: dict with keys 'x', 'y', 'width', 'height' (normalized coordinates 0-1)
        key_params: encryption parameters for 2D logistic map
        app_logger: logger instance
        
    Returns:
        encrypted_img: numpy array with only selected region encrypted
        encryption_data: dict containing indices, masks, and region info for decryption
    """
    if app_logger:
        app_logger.info(f"Partial encryption - selection_box: {selection_box}")
    
    # Convert PIL image to numpy array
    img_array = np.array(image)
    h, w, channels = img_array.shape
    
    # Convert normalized coordinates to pixel coordinates
    x = int(selection_box['x'] * w)
    y = int(selection_box['y'] * h)
    width = int(selection_box['width'] * w)
    height = int(selection_box['height'] * h)
    
    # Ensure coordinates are within bounds
    x = max(0, min(x, w - 1))
    y = max(0, min(y, h - 1))
    width = min(width, w - x)
    height = min(height, h - y)
    
    if app_logger:
        app_logger.info(f"Pixel coordinates - x:{x}, y:{y}, width:{width}, height:{height}")
    
    # Extract the selected region
    selected_region = img_array[y:y+height, x:x+width]
    
    if app_logger:
        app_logger.info(f"Selected region shape: {selected_region.shape}")
    
    # Encrypt each channel of the selected region
    r_channel = selected_region[:, :, 0]
    g_channel = selected_region[:, :, 1] 
    b_channel = selected_region[:, :, 2]
    
    # Encrypt channels
    r_enc, r_idx, r_mask, r_original_shape = encrypt_channel(r_channel, key_params, app_logger)
    g_enc, g_idx, g_mask, g_original_shape = encrypt_channel(g_channel, key_params, app_logger)
    b_enc, b_idx, b_mask, b_original_shape = encrypt_channel(b_channel, key_params, app_logger)
    
    # Create result image (copy of original)
    result_img = img_array.copy()
    
    # Replace selected region with encrypted data
    result_img[y:y+height, x:x+width, 0] = r_enc
    result_img[y:y+height, x:x+width, 1] = g_enc
    result_img[y:y+height, x:x+width, 2] = b_enc
    
    # Prepare encryption data for decryption
    encryption_data = {
        'indices': (r_idx, g_idx, b_idx),
        'masks': (r_mask, g_mask, b_mask),
        'region_shape': selected_region.shape,
        'selection_box': selection_box,
        'original_shapes': (r_original_shape, g_original_shape, b_original_shape),
        'image_dimensions': (h, w)
    }
    
    return result_img, encryption_data

def decrypt_partial_image_rgb(encrypted_img, encryption_data, app_logger=None):
    """
    Decrypt only the selected region of an RGB image.
    
    Args:
        encrypted_img: numpy array with encrypted region
        encryption_data: dict containing decryption information
        app_logger: logger instance
        
    Returns:
        decrypted_img: numpy array with decrypted region restored
    """
    if app_logger:
        app_logger.info(f"Partial decryption - encryption_data keys: {encryption_data.keys()}")
    
    # Get data from encryption_data
    indices = encryption_data['indices']
    masks = encryption_data['masks']
    original_shapes = encryption_data['original_shapes']
    selection_box = encryption_data['selection_box']
    h, w = encryption_data['image_dimensions']
    
    # Convert normalized coordinates to pixel coordinates
    x = int(selection_box['x'] * w)
    y = int(selection_box['y'] * h)
    width = int(selection_box['width'] * w)
    height = int(selection_box['height'] * h)
    
    # Ensure coordinates are within bounds
    x = max(0, min(x, w - 1))
    y = max(0, min(y, h - 1))
    width = min(width, w - x)
    height = min(height, h - y)
    
    # Extract encrypted region
    encrypted_region = encrypted_img[y:y+height, x:x+width]
    
    # Decrypt each channel
    r_enc = encrypted_region[:, :, 0]
    g_enc = encrypted_region[:, :, 1]
    b_enc = encrypted_region[:, :, 2]
    
    r_dec = decrypt_channel(r_enc, indices[0], masks[0], original_shapes[0], app_logger)
    g_dec = decrypt_channel(g_enc, indices[1], masks[1], original_shapes[1], app_logger)
    b_dec = decrypt_channel(b_enc, indices[2], masks[2], original_shapes[2], app_logger)
    
    # Create result image (copy of encrypted)
    result_img = encrypted_img.copy()
    
    # Replace selected region with decrypted data
    result_img[y:y+height, x:x+width, 0] = r_dec
    result_img[y:y+height, x:x+width, 1] = g_dec
    result_img[y:y+height, x:x+width, 2] = b_dec
    
    return result_img