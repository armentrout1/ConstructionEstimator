import numpy as np
import pandas as pd

def generate_takeoff(processed_data, scale_factor=None):
    """
    Generate a construction takeoff from processed image data or schedule data.
    
    Args:
        processed_data (dict): Data from the processed image or schedule document
        scale_factor (float, optional): Scale factor for converting pixels to real-world units
        
    Returns:
        dict: Construction takeoff data
    """
    # Check if this data is from a schedule processor
    # Schedule processor includes bedrooms, bathrooms, window_details, and door_details directly
    is_schedule_data = False
    
    # Check for keys that would be in schedule data
    if all(key in processed_data for key in ['bedrooms', 'bathrooms', 'window_details', 'door_details']):
        is_schedule_data = True
    
    # If from schedule processor, use the data directly
    if is_schedule_data:
        takeoff = {
            'square_footage': processed_data.get('square_footage', 0),
            'bedrooms': processed_data.get('bedrooms', 0),
            'bathrooms': processed_data.get('bathrooms', 0),
            'windows': processed_data.get('windows', 0),
            'doors': processed_data.get('doors', 0),
            'exterior_walls': processed_data.get('exterior_walls', 0),
            'interior_walls': processed_data.get('interior_walls', 0),
            'total_walls': processed_data.get('total_walls', 0),
            'window_details': processed_data.get('window_details', []),
            'door_details': processed_data.get('door_details', []),
            'notable_features': processed_data.get('notable_features', []),
            'assumptions': processed_data.get('assumptions', [])
        }
        
        # Add an additional assumption for clarity
        takeoff['assumptions'].append("This takeoff is based on schedule analysis from architectural documents")
        
        return takeoff
        
    # For standard image processing data:
    # Initialize the takeoff result
    takeoff = {
        'bedrooms': 0,
        'bathrooms': 0,
        'windows': len(processed_data['windows']),
        'doors': len(processed_data['doors']),
        'window_details': [],
        'door_details': [],
        'assumptions': [],
        'notable_features': []
    }
    
    # Determine scale factor if not provided
    if scale_factor is None:
        # Make an assumption based on common house plan scales
        # Assuming the average bedroom is about 100-120 sq ft
        # and average door width is 3 feet
        if processed_data['doors']:
            # Standard door widths are typically 2.5-3 feet
            avg_door_width_pixels = np.mean([door[2] for door in processed_data['doors']])
            if avg_door_width_pixels > 0:
                scale_factor = 3 / avg_door_width_pixels  # Assuming 3 ft door width
                takeoff['assumptions'].append(f"Scale factor estimated based on average door width (3 ft)")
            else:
                scale_factor = 0.02  # Fallback value
                takeoff['assumptions'].append("Door detection issue. Using default scale factor of 0.02 ft/pixel")
        elif processed_data['windows']:
            # Standard window widths are typically 2-4 feet
            avg_window_width_pixels = np.mean([window[2] for window in processed_data['windows']])
            if avg_window_width_pixels > 0:
                scale_factor = 3 / avg_window_width_pixels  # Assuming 3 ft window width
                takeoff['assumptions'].append(f"Scale factor estimated based on average window width (3 ft)")
            else:
                scale_factor = 0.02  # Fallback value
                takeoff['assumptions'].append("Window detection issue. Using default scale factor of 0.02 ft/pixel")
        else:
            # Default assumption if no doors or windows detected
            # Based on standard architectural drawing scales
            scale_factor = 0.03  # 1 pixel = 0.03 ft (improved estimate)
            takeoff['assumptions'].append("No doors or windows detected for scale reference. Using standard scale factor of 0.03 ft/pixel")
    
    # Calculate square footage
    # Convert pixel area to square feet using the scale factor squared
    square_footage = processed_data['square_footage_pixels'] * (scale_factor ** 2)
    
    # Realistic sanity check on square footage
    if square_footage < 200:
        square_footage_adjusted = 1000  # Minimum realistic house size
        adjustment_factor = square_footage_adjusted / square_footage if square_footage > 0 else 50
        scale_factor = scale_factor * np.sqrt(adjustment_factor)
        square_footage = square_footage_adjusted
        takeoff['assumptions'].append(f"Square footage was unrealistically small. Adjusted scale to estimate {square_footage_adjusted} sq ft")
    elif square_footage > 10000:
        square_footage_adjusted = 5000  # Maximum realistic house size for typical plans
        adjustment_factor = square_footage_adjusted / square_footage if square_footage > 0 else 0.5
        scale_factor = scale_factor * np.sqrt(adjustment_factor)
        square_footage = square_footage_adjusted
        takeoff['assumptions'].append(f"Square footage was unrealistically large. Adjusted scale to estimate {square_footage_adjusted} sq ft")
    
    takeoff['square_footage'] = square_footage
    
    # Convert wall lengths
    takeoff['exterior_walls'] = processed_data['wall_lengths']['exterior'] * scale_factor
    takeoff['interior_walls'] = processed_data['wall_lengths']['interior'] * scale_factor
    takeoff['total_walls'] = processed_data['wall_lengths']['total'] * scale_factor
    
    # Analyze rooms to estimate bedrooms and bathrooms
    # This is a simplified estimation - in reality, more sophisticated 
    # methods would be needed to accurately identify room types
    rooms = processed_data['rooms']
    
    # Sort rooms by area (largest to smallest)
    room_areas = [(w * h, (x, y, w, h)) for x, y, w, h in rooms]
    room_areas.sort(reverse=True)
    
    if room_areas:
        # Analyze room distribution
        num_rooms = len(room_areas)
        
        if num_rooms >= 1:
            # Largest room is likely a living room or great room
            takeoff['notable_features'].append("Great room/Living room")
            
        if num_rooms >= 2:
            # Second largest might be a kitchen or dining room
            takeoff['notable_features'].append("Kitchen/Dining area")
            
        # Estimate bathrooms (typically smaller rooms)
        small_rooms = [room for area, room in room_areas if area < np.mean([a for a, r in room_areas])]
        takeoff['bathrooms'] = min(len(small_rooms) // 2, 3)  # Rough estimate
            
        # Estimate bedrooms (typically medium-sized rooms)
        medium_rooms = [room for area, room in room_areas 
                       if area >= np.mean([a for a, r in room_areas]) * 0.7 
                       and area < np.mean([a for a, r in room_areas]) * 1.3]
        
        takeoff['bedrooms'] = len(medium_rooms)
        
        takeoff['assumptions'].append(f"Bedroom count estimated based on number of medium-sized rooms ({takeoff['bedrooms']})")
        takeoff['assumptions'].append(f"Bathroom count estimated based on number of small rooms ({takeoff['bathrooms']})")
    
    # Process windows
    for i, (x, y, w, h) in enumerate(processed_data['windows']):
        width_ft = w * scale_factor
        height_ft = h * scale_factor
        area_sq_ft = width_ft * height_ft
        
        window_type = "Standard"
        if width_ft > 5:
            window_type = "Picture/Large"
        elif width_ft < 2:
            window_type = "Small/Utility"
            
        takeoff['window_details'].append({
            'ID': f'W{i+1}',
            'Type': window_type,
            'Width (ft)': round(width_ft, 2),
            'Height (ft)': round(height_ft, 2),
            'Area (sq ft)': round(area_sq_ft, 2)
        })
    
    # Process doors
    for i, (x, y, w, h) in enumerate(processed_data['doors']):
        width_ft = w * scale_factor
        height_ft = h * scale_factor
        
        door_type = "Standard Interior"
        if width_ft > 3.5:
            door_type = "Double/Exterior"
        elif width_ft > 6:
            door_type = "Garage/Large"
            # If we find a garage door, add it to notable features
            if "Garage" not in takeoff['notable_features']:
                takeoff['notable_features'].append("Garage")
                
        takeoff['door_details'].append({
            'ID': f'D{i+1}',
            'Type': door_type,
            'Width (ft)': round(width_ft, 2),
            'Height (ft)': round(height_ft, 2)
        })
    
    # Add other notable features based on layout analysis
    # This would require more sophisticated analysis in a real application
    if takeoff['square_footage'] > 2500:
        takeoff['notable_features'].append("Large floor plan (>2500 sq ft)")
    
    # Look for potential kitchen island (small rectangle in what might be a kitchen)
    # This is a very simplified heuristic
    if rooms and processed_data['wall_lines']['horizontal']:
        kitchen_area_found = False
        for x, y, w, h in rooms:
            # Check if there are small objects inside this room
            potential_island = False
            for contour_x, contour_y, contour_w, contour_h in rooms:
                if (x < contour_x < x + w and 
                    y < contour_y < y + h and
                    contour_w < w/2 and
                    contour_h < h/2):
                    potential_island = True
                    break
            
            if potential_island:
                takeoff['notable_features'].append("Potential kitchen island")
                break
    
    # Add standard disclaimer to assumptions
    takeoff['assumptions'].append("This takeoff is based on automated image analysis and should be verified by a professional estimator")
    
    return takeoff
