import pandas as pd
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
    # Create buffer for CSV data
    buffer = io.StringIO()
    
    # Create main dataframe
    main_data = {
        'Metric': [
            'Square Footage', 
            'Bedrooms', 
            'Bathrooms',
            'Windows (Total)', 
            'Doors (Total)',
            'Exterior Walls (lin. ft)',
            'Interior Walls (lin. ft)',
            'Total Wall Length (lin. ft)'
        ],
        'Value': [
            f"{takeoff_data['square_footage']:.2f}",
            str(takeoff_data['bedrooms']),
            str(takeoff_data['bathrooms']),
            str(takeoff_data['windows']),
            str(takeoff_data['doors']),
            f"{takeoff_data['exterior_walls']:.2f}",
            f"{takeoff_data['interior_walls']:.2f}",
            f"{takeoff_data['total_walls']:.2f}"
        ]
    }
    
    main_df = pd.DataFrame(main_data)
    main_df.to_csv(buffer, index=False)
    
    # Add a blank line
    buffer.write("\n")
    
    # Add window details
    buffer.write("WINDOW DETAILS\n")
    if takeoff_data['window_details']:
        window_df = pd.DataFrame(takeoff_data['window_details'])
        window_df.to_csv(buffer, index=False)
    else:
        buffer.write("No window details available\n")
    
    # Add a blank line
    buffer.write("\n")
    
    # Add door details
    buffer.write("DOOR DETAILS\n")
    if takeoff_data['door_details']:
        door_df = pd.DataFrame(takeoff_data['door_details'])
        door_df.to_csv(buffer, index=False)
    else:
        buffer.write("No door details available\n")
    
    # Add a blank line
    buffer.write("\n")
    
    # Add notable features
    buffer.write("NOTABLE FEATURES\n")
    for i, feature in enumerate(takeoff_data['notable_features']):
        buffer.write(f"{i+1},{feature}\n")
    
    # Add a blank line
    buffer.write("\n")
    
    # Add assumptions
    buffer.write("ASSUMPTIONS\n")
    for i, assumption in enumerate(takeoff_data['assumptions']):
        buffer.write(f"{i+1},{assumption}\n")
    
    # Get the CSV data as a string
    csv_data = buffer.getvalue()
    buffer.close()
    
    return csv_data
