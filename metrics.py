import numpy as np
import cv2
from scipy.stats import chi2
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import io
import base64

def entropy(img):
    """Calculate Shannon entropy of an image"""
    hist, _ = np.histogram(img.flatten(), bins=256, range=(0,256), density=True)
    hist = hist[hist > 0]
    return -np.sum(hist * np.log2(hist))

def psnr(img1, img2):
    """Calculate Peak Signal-to-Noise Ratio between two images"""
    mse = np.mean((img1.astype(np.float64) - img2.astype(np.float64)) ** 2)
    if mse == 0:
        return float('inf')
    PIXEL_MAX = 255.0
    return 20 * np.log10(PIXEL_MAX / np.sqrt(mse))

def mse(img1, img2):
    """Calculate Mean Squared Error between two images"""
    return np.mean((img1.astype(np.float64) - img2.astype(np.float64)) ** 2)

def ssim(img1, img2):
    """Calculate Structural Similarity Index between two images"""
    # Convert to grayscale if needed
    if len(img1.shape) == 3:
        img1 = cv2.cvtColor(img1, cv2.COLOR_RGB2GRAY)
    if len(img2.shape) == 3:
        img2 = cv2.cvtColor(img2, cv2.COLOR_RGB2GRAY)
    
    # Calculate means
    mu1 = np.mean(img1)
    mu2 = np.mean(img2)
    
    # Calculate variances and covariance
    var1 = np.var(img1)
    var2 = np.var(img2)
    cov = np.mean((img1 - mu1) * (img2 - mu2))
    
    # Constants
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2
    
    # Calculate SSIM
    numerator = (2 * mu1 * mu2 + c1) * (2 * cov + c2)
    denominator = (mu1**2 + mu2**2 + c1) * (var1 + var2 + c2)
    
    return numerator / denominator

def correlation_coefficient(img1, img2):
    """Calculate correlation coefficient between two images"""
    img1_flat = img1.flatten().astype(np.float64)
    img2_flat = img2.flatten().astype(np.float64)
    
    corr_coeff = np.corrcoef(img1_flat, img2_flat)[0, 1]
    return corr_coeff if not np.isnan(corr_coeff) else 0

def npcr(img1, img2):
    """Calculate Number of Pixels Change Rate"""
    if img1.shape != img2.shape:
        return 0
    
    diff = img1 != img2
    return np.sum(diff) / img1.size * 100

def uaci(img1, img2):
    """Calculate Unified Average Changing Intensity"""
    if img1.shape != img2.shape:
        return 0
    
    diff = np.abs(img1.astype(np.float64) - img2.astype(np.float64))
    return np.mean(diff) / 255 * 100

def histogram_randomness_test(img):
    """Perform histogram-based randomness assessment for encrypted images"""
    hist, _ = np.histogram(img.flatten(), bins=256, range=(0, 256))
    
    # Calculate histogram variance (lower variance = more uniform = better)
    hist_normalized = hist / np.sum(hist)
    ideal_frequency = 1.0 / 256  # Perfect uniform distribution
    variance = np.var(hist_normalized)
    
    # Calculate standard deviation from ideal uniform distribution
    deviations = np.abs(hist_normalized - ideal_frequency)
    max_deviation = np.max(deviations)
    avg_deviation = np.mean(deviations)
    
    # Score based on how close to uniform the distribution is
    # Lower variance and deviations = better randomness
    uniformity_score = max(0, 100 * (1 - variance * 256))  # Scale variance
    deviation_score = max(0, 100 * (1 - avg_deviation * 256))  # Scale avg deviation
    
    # Combined randomness score (0-100, higher is better)
    randomness_score = (uniformity_score + deviation_score) / 2
    
    # Pass if score is above 70% (good randomness)
    passes_test = randomness_score >= 70
    
    return float(randomness_score), float(max_deviation * 256), bool(passes_test)

def histogram_uniformity(img):
    """Calculate histogram uniformity score"""
    hist, _ = np.histogram(img.flatten(), bins=256, range=(0, 256))
    # Normalize histogram
    hist_norm = hist / np.sum(hist)
    # Calculate uniformity (closer to 1/256 = 0.00391 is better)
    ideal_uniform = 1.0 / 256
    uniformity_score = 1 - np.std(hist_norm) / ideal_uniform
    return max(0, uniformity_score) * 100

def calculate_encryption_metrics(original_img, encrypted_img):
    """Calculate comprehensive encryption quality metrics"""
    
    # Convert to numpy arrays if needed
    if hasattr(original_img, 'shape'):
        orig = original_img
    else:
        orig = np.array(original_img)
    
    if hasattr(encrypted_img, 'shape'):
        enc = encrypted_img
    else:
        enc = np.array(encrypted_img)
    
    metrics = {}
    
    # Information entropy (convert to float)
    metrics['original_entropy'] = float(entropy(orig))
    metrics['encrypted_entropy'] = float(entropy(enc))
    
    # PSNR and MSE (convert to float)
    metrics['psnr'] = float(psnr(orig, enc))
    metrics['mse'] = float(mse(orig, enc))
    
    # SSIM (convert to float)
    metrics['ssim'] = float(ssim(orig, enc))
    
    # Correlation coefficient (convert to float)
    metrics['correlation'] = float(correlation_coefficient(orig, enc))
    
    # NPCR and UACI (convert to float)
    metrics['npcr'] = float(npcr(orig, enc))
    metrics['uaci'] = float(uaci(orig, enc))
    
    # Histogram randomness test
    randomness_score, max_deviation, is_random = histogram_randomness_test(enc)
    metrics['randomness_score'] = float(randomness_score)
    metrics['max_deviation'] = float(max_deviation)
    metrics['passes_randomness_test'] = bool(is_random)  # Convert to Python bool
    
    # Histogram uniformity (convert to float)
    metrics['histogram_uniformity'] = float(histogram_uniformity(enc))
    
    return metrics

def generate_metrics_visualizations(original_img, encrypted_img, metrics):
    """Generate visualization charts for metrics"""
    
    # Create figure with subplots
    fig, axes = plt.subplots(2, 3, figsize=(15, 10))
    fig.suptitle('Image Encryption Analysis', fontsize=16, fontweight='bold')
    
    # 1. Histogram comparison
    axes[0, 0].hist(original_img.flatten(), bins=50, alpha=0.7, label='Original', color='blue')
    axes[0, 0].hist(encrypted_img.flatten(), bins=50, alpha=0.7, label='Encrypted', color='red')
    axes[0, 0].set_title('Pixel Intensity Histograms')
    axes[0, 0].set_xlabel('Pixel Intensity')
    axes[0, 0].set_ylabel('Frequency')
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)
    
    # 2. Entropy comparison
    entropies = [metrics['original_entropy'], metrics['encrypted_entropy']]
    entropy_labels = ['Original', 'Encrypted']
    bars1 = axes[0, 1].bar(entropy_labels, entropies, color=['blue', 'red'], alpha=0.7)
    axes[0, 1].set_title('Information Entropy')
    axes[0, 1].set_ylabel('Entropy (bits)')
    axes[0, 1].grid(True, alpha=0.3)
    # Add value labels on bars
    for bar, val in zip(bars1, entropies):
        axes[0, 1].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1, 
                       f'{val:.2f}', ha='center', va='bottom')
    
    # 3. Quality metrics
    quality_metrics = ['PSNR', 'SSIM', 'Correlation']
    quality_values = [metrics['psnr'], metrics['ssim'] * 100, abs(metrics['correlation']) * 100]
    bars2 = axes[0, 2].bar(quality_metrics, quality_values, color=['green', 'orange', 'purple'], alpha=0.7)
    axes[0, 2].set_title('Image Quality Metrics')
    axes[0, 2].set_ylabel('Value')
    axes[0, 2].grid(True, alpha=0.3)
    # Add value labels
    for bar, val in zip(bars2, quality_values):
        axes[0, 2].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1, 
                       f'{val:.2f}', ha='center', va='bottom')
    
    # 4. Security metrics
    security_metrics = ['NPCR (%)', 'UACI (%)', 'Uniformity (%)']
    security_values = [metrics['npcr'], metrics['uaci'], metrics['histogram_uniformity']]
    bars3 = axes[1, 0].bar(security_metrics, security_values, color=['cyan', 'magenta', 'yellow'], alpha=0.7)
    axes[1, 0].set_title('Security Metrics')
    axes[1, 0].set_ylabel('Percentage (%)')
    axes[1, 0].grid(True, alpha=0.3)
    # Add value labels
    for bar, val in zip(bars3, security_values):
        axes[1, 0].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1, 
                       f'{val:.2f}%', ha='center', va='bottom')
    
    # 5. Randomness test visualization
    randomness_labels = ['Randomness Score', 'Threshold (70)']
    randomness_values = [metrics['randomness_score'], 70]
    colors = ['green' if metrics['randomness_score'] >= 70 else 'red', 'blue']
    bars4 = axes[1, 1].bar(randomness_labels, randomness_values, color=colors, alpha=0.7)
    axes[1, 1].set_title('Histogram Randomness Test')
    axes[1, 1].set_ylabel('Randomness Score')
    axes[1, 1].set_ylim(0, 100)
    axes[1, 1].grid(True, alpha=0.3)
    # Add pass/fail annotation
    test_result = "PASS" if metrics['passes_randomness_test'] else "FAIL"
    axes[1, 1].text(0.5, 50, f'Test: {test_result}\nScore: {metrics["randomness_score"]:.1f}%', 
                   ha='center', va='center', fontsize=12, fontweight='bold',
                   bbox=dict(boxstyle="round,pad=0.3", facecolor='lightgreen' if metrics['passes_randomness_test'] else 'lightcoral'))
    
    # 6. Summary metrics table
    axes[1, 2].axis('off')
    summary_data = [
        ['Metric', 'Value', 'Status'],
        ['Entropy (Original)', f"{metrics['original_entropy']:.3f}", ''],
        ['Entropy (Encrypted)', f"{metrics['encrypted_entropy']:.3f}", 'Good' if metrics['encrypted_entropy'] > 7.5 else 'Fair'],
        ['PSNR (dB)', f"{metrics['psnr']:.2f}", 'Good' if metrics['psnr'] < 30 else 'Fair'],
        ['Correlation', f"{metrics['correlation']:.6f}", 'Good' if abs(metrics['correlation']) < 0.1 else 'Fair'],
        ['NPCR (%)', f"{metrics['npcr']:.2f}%", 'Good' if metrics['npcr'] > 90 else 'Fair'],
        ['UACI (%)', f"{metrics['uaci']:.2f}%", 'Good' if 30 < metrics['uaci'] < 36 else 'Fair'],
        ['Randomness Test', test_result, 'Good' if metrics['passes_randomness_test'] else 'Needs Review']
    ]
    
    table = axes[1, 2].table(cellText=summary_data[1:], colLabels=summary_data[0], 
                           cellLoc='center', loc='center', bbox=[0, 0, 1, 1])
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.5)
    axes[1, 2].set_title('Metrics Summary', pad=20)
    
    # Adjust layout
    plt.tight_layout()
    
    # Convert plot to base64 string
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
    buffer.seek(0)
    plot_data = base64.b64encode(buffer.getvalue()).decode()
    plt.close()
    
    return plot_data 