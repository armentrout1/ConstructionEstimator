import fitz  # PyMuPDF for PDF processing
import re
import pandas as pd
import numpy as np
import os
import tempfile
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def extract_text_from_pdf(pdf_path):
    """
    Extract text content from a PDF file
    
    Args:
        pdf_path (str): Path to the PDF file
        
    Returns:
        str: Extracted text content
    """
    try:
        doc = fitz.open(pdf_path)
        text_content = ""
        
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            text_content += page.get_text()
            
        return text_content
    except Exception as e:
        logger.error(f"Error extracting text from PDF: {str(e)}")
        raise

def detect_document_type(text_content):
    """
    Determine the type of architectural document based on its content
    
    Args:
        text_content (str): Text content of the document
        
    Returns:
        str: Document type ('schedule', 'floor_plan', or 'unknown')
    """
    # Keywords that suggest it's a schedule/table document
    schedule_keywords = [
        'schedule', 'finish', 'door', 'window', 'room', 'fixture',
        'material', 'hardware', 'equipment', 'furniture'
    ]
    
    # Keywords that suggest it's a floor plan
    floor_plan_keywords = [
        'floor plan', 'layout', 'elevation', 'section', 'detail'
    ]
    
    # Count occurrences of each type of keyword
    schedule_count = sum(1 for keyword in schedule_keywords 
                         if re.search(r'\b' + keyword + r'\b', text_content.lower()))
    floor_plan_count = sum(1 for keyword in floor_plan_keywords 
                           if re.search(r'\b' + keyword + r'\b', text_content.lower()))
    
    # Determine document type based on keyword counts
    if schedule_count > floor_plan_count:
        return 'schedule'
    elif floor_plan_count > 0:
        return 'floor_plan'
    else:
        return 'unknown'

def extract_door_schedule(text_content):
    """
    Extract door information from a door schedule table in text format
    
    Args:
        text_content (str): Text content of the document
        
    Returns:
        dict: Extracted door information
    """
    doors = []
    doors_count = 0
    
    # Look for patterns like "3'-0"x6'-8"" or similar door dimensions
    door_size_pattern = r'(\d+\'[\-\s]?\d+\"?)[\s\-x]+(\d+\'[\-\s]?\d+\"?)'
    door_matches = re.finditer(door_size_pattern, text_content)
    
    # Extract unique door dimensions
    door_sizes = set()
    for match in door_matches:
        width, height = match.groups()
        door_sizes.add((width, height))
        doors_count += 1
    
    # Create door objects
    for width, height in door_sizes:
        # Determine door type based on width
        width_cleaned = re.sub(r'[^\d\']', '', width)
        if "3'" in width_cleaned:
            door_type = "Entry Door"
        elif "2'" in width_cleaned:
            door_type = "Standard Door"
        else:
            door_type = "Unknown Door"
            
        doors.append({
            "type": door_type,
            "width": width,
            "height": height,
            "width_unit": "ft-in",
            "height_unit": "ft-in",
            "location": "From schedule"
        })
    
    return {
        "doors": doors_count,
        "door_details": doors
    }

def extract_room_information(text_content):
    """
    Extract room information from schedules
    
    Args:
        text_content (str): Text content of the document
        
    Returns:
        dict: Extracted room information
    """
    rooms = {}
    bedrooms = 0
    bathrooms = 0
    
    # Look for room names with bedroom pattern
    bedroom_pattern = r'BEDROOM\s+(\d+)'
    bedroom_matches = re.finditer(bedroom_pattern, text_content)
    for match in bedroom_matches:
        bedrooms += 1
        rooms[f"Bedroom {match.group(1)}"] = {"type": "Bedroom"}
    
    # Look for bathrooms
    bathroom_pattern = r'\bBATH\b'
    bathroom_matches = re.findall(bathroom_pattern, text_content)
    bathrooms = len(bathroom_matches)
    
    # Look for other common rooms
    common_rooms = ['LIVING', 'DINING', 'KITCHEN', 'HALL']
    for room in common_rooms:
        if re.search(r'\b' + room + r'\b', text_content):
            rooms[room.title()] = {"type": room.title()}
    
    return {
        "rooms": rooms,
        "bedrooms": bedrooms,
        "bathrooms": bathrooms
    }

def extract_measurements_from_text(text_content):
    """
    Extract general measurements from text content
    
    Args:
        text_content (str): Text content of the document
        
    Returns:
        dict: Extracted measurements
    """
    # Look for square footage mentions
    sq_ft_pattern = r'(\d+[\,\.]?\d*)\s*(?:sq\.?\s*ft\.?|square\s*feet)'
    sq_ft_match = re.search(sq_ft_pattern, text_content, re.IGNORECASE)
    
    square_footage = 0
    if sq_ft_match:
        square_footage = float(sq_ft_match.group(1).replace(',', ''))
    else:
        # Estimate based on typical sizes
        # Standard sizes based on number of bedrooms
        room_info = extract_room_information(text_content)
        bedrooms = room_info['bedrooms']
        if bedrooms == 1:
            square_footage = 750  # Typical 1BR
        elif bedrooms == 2:
            square_footage = 1100  # Typical 2BR
        elif bedrooms == 3:
            square_footage = 1500  # Typical 3BR
        elif bedrooms >= 4:
            square_footage = 2000 + (bedrooms - 4) * 400  # Typical 4BR+
        else:
            square_footage = 1000  # Default
    
    # Wall measurements are harder to extract from text alone
    # We'll use statistical averages based on square footage
    
    # On average, perimeter is approximately 4 * sqrt(area)
    perimeter = 4 * np.sqrt(square_footage)
    
    # Typically exterior walls make up the perimeter
    exterior_walls = perimeter
    
    # Interior walls vary, but typically around 0.5-0.75 linear feet per sq ft
    interior_walls = square_footage * 0.6
    
    total_walls = exterior_walls + interior_walls
    
    return {
        "square_footage": square_footage,
        "exterior_walls": exterior_walls,
        "interior_walls": interior_walls,
        "total_walls": total_walls
    }

def extract_window_information(text_content):
    """
    Extract window information from text content
    
    Args:
        text_content (str): Text content of the document
        
    Returns:
        dict: Extracted window information
    """
    windows = []
    windows_count = 0
    
    # Look for window mentions or window-related keywords
    window_pattern = r'WINDOW|GLAZING'
    if re.search(window_pattern, text_content, re.IGNORECASE):
        # Look for window sizes, similar to door sizes
        window_size_pattern = r'(\d+\'[\-\s]?\d+\"?)[\s\-x]+(\d+\'[\-\s]?\d+\"?)'
        window_matches = re.finditer(window_size_pattern, text_content)
        
        window_sizes = set()
        for match in window_matches:
            width, height = match.groups()
            if "DOOR" not in text_content[max(0, match.start()-20):match.start()]:
                window_sizes.add((width, height))
                windows_count += 1
        
        for width, height in window_sizes:
            windows.append({
                "type": "Standard Window",
                "width": width,
                "height": height,
                "width_unit": "ft-in",
                "height_unit": "ft-in",
                "location": "From schedule"
            })
    
    # If no specific windows found, estimate based on square footage and bedrooms
    if not windows:
        room_info = extract_room_information(text_content)
        measurements = extract_measurements_from_text(text_content)
        bedrooms = room_info['bedrooms']
        
        # Typical window counts: living room (2), bedrooms (1 each), kitchen (1), bathroom (1)
        windows_count = 2 + bedrooms + 1 + 1
        
        # Add general windows
        for i in range(windows_count):
            # Assign types based on room conventions
            if i < 2:
                window_type = "Living Room Window"
            elif i < 2 + bedrooms:
                window_type = f"Bedroom Window"
            elif i == 2 + bedrooms:
                window_type = "Kitchen Window"
            else:
                window_type = "Bathroom Window"
                
            windows.append({
                "type": window_type,
                "width": "3'-0\"",
                "height": "4'-0\"",
                "width_unit": "ft-in",
                "height_unit": "ft-in",
                "location": "Estimated"
            })
    
    return {
        "windows": windows_count,
        "window_details": windows
    }

def process_schedule_document(pdf_path):
    """
    Process a schedule-type PDF document to extract construction information
    
    Args:
        pdf_path (str): Path to the PDF file
        
    Returns:
        dict: Extracted construction information
    """
    try:
        # Extract text content
        text_content = extract_text_from_pdf(pdf_path)
        
        # Identify document type
        doc_type = detect_document_type(text_content)
        
        if doc_type != 'schedule':
            logger.warning(f"Document type detected as {doc_type}, not a schedule document.")
        
        # Extract door information
        door_info = extract_door_schedule(text_content)
        
        # Extract room information
        room_info = extract_room_information(text_content)
        
        # Extract measurements
        measurements = extract_measurements_from_text(text_content)
        
        # Extract window information
        window_info = extract_window_information(text_content)
        
        # Extract notable features
        notable_features = []
        if "DECK" in text_content or "PATIO" in text_content:
            notable_features.append("Exterior deck or patio")
        
        if "FIREPLACE" in text_content:
            notable_features.append("Fireplace")
            
        if "SKYLIGHT" in text_content:
            notable_features.append("Skylights")
        
        # Combine all extracted information
        result = {
            **measurements,
            **room_info,
            **door_info,
            **window_info,
            "notable_features": notable_features,
            "assumptions": [
                "Measurements estimated from schedule information",
                "Room count extracted from door and room schedules",
                "Window and door details extracted from available specifications"
            ]
        }
        
        return result
        
    except Exception as e:
        logger.error(f"Error processing schedule document: {str(e)}")
        raise