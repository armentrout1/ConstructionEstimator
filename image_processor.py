import cv2
import numpy as np
import os
import fitz  # PyMuPDF for PDF processing
from PIL import Image
import io

def process_image(image_path):
    """
    Process a house plan image to identify walls, rooms, windows, and doors.
    
    Args:
        image_path (str): Path to the image file
        
    Returns:
        dict: Processed image data with detected features
    """
    # Read the image
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError("Could not read image file")
    
    # Get image dimensions
    height, width = img.shape[:2]
    
    # Create a grayscale version for processing
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # Apply Gaussian blur to reduce noise
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    
    # Apply thresholding to create a binary image
    _, binary = cv2.threshold(blurred, 200, 255, cv2.THRESH_BINARY_INV)
    
    # Find contours in the binary image
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    # Filter contours to identify walls
    wall_contours = []
    for contour in contours:
        area = cv2.contourArea(contour)
        if area > 100:  # Filter small contours
            wall_contours.append(contour)
    
    # Detect rectangular shapes (possible rooms)
    rooms = []
    for contour in wall_contours:
        epsilon = 0.02 * cv2.arcLength(contour, True)
        approx = cv2.approxPolyDP(contour, epsilon, True)
        
        if len(approx) == 4:  # Rectangle has 4 points
            x, y, w, h = cv2.boundingRect(approx)
            rooms.append((x, y, w, h))
    
    # Detect lines to identify walls
    edges = cv2.Canny(blurred, 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=50, minLineLength=50, maxLineGap=5)
    
    # Separate horizontal and vertical lines for wall analysis
    horizontal_lines = []
    vertical_lines = []
    
    if lines is not None:
        for line in lines:
            x1, y1, x2, y2 = line[0]
            if abs(y2 - y1) < abs(x2 - x1):  # Horizontal line
                horizontal_lines.append(((x1, y1), (x2, y2)))
            else:  # Vertical line
                vertical_lines.append(((x1, y1), (x2, y2)))
    
    # Calculate wall lengths
    total_wall_length = 0
    exterior_wall_length = 0
    interior_wall_length = 0
    
    # Assuming exterior walls are the outermost lines
    if horizontal_lines and vertical_lines:
        # Sort by position
        h_sorted = sorted(horizontal_lines, key=lambda l: min(l[0][1], l[1][1]))
        v_sorted = sorted(vertical_lines, key=lambda l: min(l[0][0], l[1][0]))
        
        # Get the topmost, bottommost, leftmost, and rightmost lines
        top_line = h_sorted[0]
        bottom_line = h_sorted[-1]
        left_line = v_sorted[0]
        right_line = v_sorted[-1]
        
        # Calculate exterior wall length (perimeter)
        exterior_wall_length = (
            abs(top_line[1][0] - top_line[0][0]) +
            abs(bottom_line[1][0] - bottom_line[0][0]) +
            abs(left_line[1][1] - left_line[0][1]) +
            abs(right_line[1][1] - right_line[0][1])
        )
        
        # Calculate total wall length
        for line in horizontal_lines + vertical_lines:
            (x1, y1), (x2, y2) = line
            total_wall_length += np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
        
        # Interior walls are total minus exterior
        interior_wall_length = total_wall_length - exterior_wall_length
    
    # Detect windows and doors
    # (This is simplified - in a real application, more sophisticated 
    # detection would be needed)
    windows = []
    doors = []
    
    # Simplified detection: looking for small rectangles near walls
    # Could be either windows or doors
    for contour in contours:
        area = cv2.contourArea(contour)
        if 100 < area < 1000:  # Small-medium sized rectangular regions
            x, y, w, h = cv2.boundingRect(contour)
            aspect_ratio = float(w) / h
            
            # Rough heuristic - doors tend to be taller
            if 0.1 < aspect_ratio < 0.5:
                doors.append((x, y, w, h))
            # Windows tend to be wider
            elif 0.5 <= aspect_ratio < 2.0:
                windows.append((x, y, w, h))
    
    # Estimate square footage based on the area of the largest contour
    if wall_contours:
        largest_contour = max(wall_contours, key=cv2.contourArea)
        pixel_area = cv2.contourArea(largest_contour)
        # This is just a pixel count; would need scale information to convert to actual area
        square_footage_pixels = pixel_area
    else:
        square_footage_pixels = width * height  # Fallback to image dimensions
    
    # Return the processed data
    return {
        'width': width,
        'height': height,
        'rooms': rooms,
        'wall_lines': {
            'horizontal': horizontal_lines,
            'vertical': vertical_lines
        },
        'wall_lengths': {
            'total': total_wall_length,
            'exterior': exterior_wall_length,
            'interior': interior_wall_length
        },
        'windows': windows,
        'doors': doors,
        'square_footage_pixels': square_footage_pixels
    }

def process_pdf(pdf_path):
    """
    Process a PDF containing house plans to extract and analyze images.
    
    Args:
        pdf_path (str): Path to the PDF file
        
    Returns:
        dict: Processed data from the PDF pages
    """
    # Open the PDF file
    doc = fitz.open(pdf_path)
    
    # Initialize a combined result dictionary
    combined_results = {
        'width': 0,
        'height': 0,
        'rooms': [],
        'wall_lines': {
            'horizontal': [],
            'vertical': []
        },
        'wall_lengths': {
            'total': 0,
            'exterior': 0,
            'interior': 0
        },
        'windows': [],
        'doors': [],
        'square_footage_pixels': 0
    }
    
    # Process each page
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        
        # Get a pixmap (image) of the page
        pix = page.get_pixmap()
        
        # Convert to an image that OpenCV can process
        img_data = pix.tobytes("png")
        img = cv2.imdecode(np.frombuffer(img_data, np.uint8), cv2.IMREAD_COLOR)
        
        # Save to a temporary file
        temp_img_path = f"temp_page_{page_num}.png"
        cv2.imwrite(temp_img_path, img)
        
        try:
            # Process the image
            page_results = process_image(temp_img_path)
            
            # Merge the results
            combined_results['width'] = max(combined_results['width'], page_results['width'])
            combined_results['height'] = max(combined_results['height'], page_results['height'])
            combined_results['rooms'].extend(page_results['rooms'])
            combined_results['wall_lines']['horizontal'].extend(page_results['wall_lines']['horizontal'])
            combined_results['wall_lines']['vertical'].extend(page_results['wall_lines']['vertical'])
            combined_results['wall_lengths']['total'] += page_results['wall_lengths']['total']
            combined_results['wall_lengths']['exterior'] += page_results['wall_lengths']['exterior']
            combined_results['wall_lengths']['interior'] += page_results['wall_lengths']['interior']
            combined_results['windows'].extend(page_results['windows'])
            combined_results['doors'].extend(page_results['doors'])
            combined_results['square_footage_pixels'] += page_results['square_footage_pixels']
            
        finally:
            # Clean up the temporary file
            if os.path.exists(temp_img_path):
                os.unlink(temp_img_path)
    
    return combined_results
