import cv2
import numpy as np
import os
import fitz  # PyMuPDF for PDF processing
from PIL import Image
import io
import tempfile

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
    
    # Use adaptive thresholding which works better with varying lighting conditions
    binary = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                  cv2.THRESH_BINARY_INV, 11, 2)
    
    # Apply morphological operations to clean up the binary image
    kernel = np.ones((3, 3), np.uint8)
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=1)
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
    
    # Find contours in the binary image with hierarchical information
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    
    # Filter contours to identify walls (more sophisticated approach)
    wall_contours = []
    for i, contour in enumerate(contours):
        area = cv2.contourArea(contour)
        perimeter = cv2.arcLength(contour, True)
        
        # Filter based on area and perimeter (to catch meaningful shapes)
        if area > 100 and perimeter > 40:
            # Calculate contour compactness (helps identify walls vs furniture)
            compactness = 4 * np.pi * area / (perimeter * perimeter) if perimeter > 0 else 0
            
            # Walls tend to have low compactness (not circular)
            if compactness < 0.6:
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
    
    # Detect windows and doors with improved algorithm
    windows = []
    doors = []
    
    # Use Hough circles to detect potential windows (many windows are drawn with arcs)
    circles = cv2.HoughCircles(
        blurred, 
        cv2.HOUGH_GRADIENT, 
        dp=1.2, 
        minDist=20, 
        param1=50, 
        param2=30, 
        minRadius=5, 
        maxRadius=30
    )
    
    potential_window_locations = []
    if circles is not None:
        # Use uint16 for integer conversion to ensure compatibility
        circles = np.uint16(np.around(circles))
        for i in circles[0, :]:
            potential_window_locations.append((i[0], i[1]))
    
    # Look for rectangles that might be doors or windows
    for contour in contours:
        area = cv2.contourArea(contour)
        if 100 < area < 2000:  # Small-medium sized regions
            x, y, w, h = cv2.boundingRect(contour)
            aspect_ratio = float(w) / h
            rect = cv2.minAreaRect(contour)
            box = cv2.boxPoints(rect)
            box = np.int32(box)  # Using int32 instead of int0
            rect_area = cv2.contourArea(box)
            
            # Check if this rectangle is near a wall - we're only interested in openings in walls
            near_wall = False
            for wall_contour in wall_contours:
                dist = cv2.pointPolygonTest(wall_contour, (x + w//2, y + h//2), True)
                if abs(dist) < 20:  # Within 20 pixels of a wall
                    near_wall = True
                    break
            
            if near_wall:
                # Check if it might be a window - windows often have circles or arcs
                is_near_circle = False
                for cx, cy in potential_window_locations:
                    if x <= cx <= x+w and y <= cy <= y+h:
                        is_near_circle = True
                        break
                
                # Use aspect ratio and other heuristics to classify
                if is_near_circle or 0.5 <= aspect_ratio <= 2.0:
                    # Windows tend to be close to a square or wider than tall
                    windows.append((x, y, w, h))
                elif 0.1 < aspect_ratio < 0.5:
                    # Doors tend to be taller than wide
                    doors.append((x, y, w, h))
                elif area > 500 and rect_area > 0 and area/rect_area > 0.7:
                    # Larger rectangular areas that are mostly filled
                    # are more likely to be doors
                    doors.append((x, y, w, h))
    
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
        
        # Use a temporary file with proper cleanup
        with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp_file:
            temp_img_path = tmp_file.name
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
