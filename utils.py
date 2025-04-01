import csv
import io
import json

def save_takeoff_to_csv(takeoff_data):
    """
    Convert takeoff data to CSV format for export.
    
    Args:
        takeoff_data (dict): The takeoff data to export
        
    Returns:
        str: CSV data as a string
    """
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header row
    writer.writerow(["Construction Takeoff Report"])
    writer.writerow([])
    
    # Basic Information section
    writer.writerow(["BASIC INFORMATION"])
    writer.writerow(["Square Footage", f"{takeoff_data['square_footage']:.2f} sq ft"])
    writer.writerow(["Bedrooms", takeoff_data['bedrooms']])
    writer.writerow(["Bathrooms", takeoff_data['bathrooms']])
    writer.writerow([])
    
    # Wall Measurements section
    writer.writerow(["WALL MEASUREMENTS"])
    writer.writerow(["Exterior Walls", f"{takeoff_data['exterior_walls']:.2f} linear ft"])
    writer.writerow(["Interior Walls", f"{takeoff_data['interior_walls']:.2f} linear ft"])
    writer.writerow(["Total Wall Length", f"{takeoff_data['total_walls']:.2f} linear ft"])
    writer.writerow([])
    
    # Openings section
    writer.writerow(["OPENINGS"])
    writer.writerow(["Total Windows", takeoff_data['windows']])
    writer.writerow(["Total Doors", takeoff_data['doors']])
    writer.writerow([])
    
    # Window Details
    if takeoff_data['window_details']:
        writer.writerow(["WINDOW DETAILS"])
        writer.writerow(["Type", "Width", "Height", "Location"])
        for window in takeoff_data['window_details']:
            writer.writerow([
                window.get("type", "Standard"),
                f"{window.get('width', 'N/A')} {window.get('width_unit', 'ft')}",
                f"{window.get('height', 'N/A')} {window.get('height_unit', 'ft')}",
                window.get("location", "N/A")
            ])
        writer.writerow([])
    
    # Door Details
    if takeoff_data['door_details']:
        writer.writerow(["DOOR DETAILS"])
        writer.writerow(["Type", "Width", "Height", "Location"])
        for door in takeoff_data['door_details']:
            writer.writerow([
                door.get("type", "Standard"),
                f"{door.get('width', 'N/A')} {door.get('width_unit', 'ft')}",
                f"{door.get('height', 'N/A')} {door.get('height_unit', 'ft')}",
                door.get("location", "N/A")
            ])
        writer.writerow([])
    
    # Notable Features
    if takeoff_data['notable_features']:
        writer.writerow(["NOTABLE FEATURES"])
        for feature in takeoff_data['notable_features']:
            writer.writerow([feature])
        writer.writerow([])
    
    # Assumptions
    if takeoff_data['assumptions']:
        writer.writerow(["ASSUMPTIONS"])
        for assumption in takeoff_data['assumptions']:
            writer.writerow([assumption])
    
    # Get the CSV data as a string
    csv_data = output.getvalue()
    output.close()
    
    return csv_data