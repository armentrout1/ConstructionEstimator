import streamlit as st
import os
import tempfile
from PIL import Image
import io
import pandas as pd
import numpy as np
import cv2
from datetime import datetime
import logging

from image_processor import process_image, process_pdf
from takeoff_generator import generate_takeoff
from utils import save_takeoff_to_csv
from database import save_takeoff_to_db
from projects import show_projects_page
from schedule_processor import process_schedule_document, extract_text_from_pdf, detect_document_type

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Set page configuration
st.set_page_config(
    page_title="Construction Takeoff Generator",
    page_icon="🏗️",
    layout="wide"
)

# Session state for navigation
if 'page' not in st.session_state:
    st.session_state.page = 'home'

# Function to switch pages
def set_page(page_name):
    st.session_state.page = page_name

# Navigation
col1, col2 = st.columns([1, 9])
with col1:
    st.image("generated-icon.png", width=80)
with col2:
    st.title("Construction Takeoff Generator")

# Navigation tabs
tab1, tab2 = st.tabs(["Generate Takeoff", "Saved Projects"])

if tab1.button("Generate New Takeoff", key="btn_takeoff"):
    set_page('home')
    
if tab2.button("View Saved Projects", key="btn_projects"):
    set_page('projects')

# Show the selected page
if st.session_state.page == 'projects':
    show_projects_page()
    st.stop()

# Main App - Home page
st.markdown("""
Upload house plan images or PDFs to generate a detailed construction takeoff.
This tool analyzes floor plans to estimate square footage, count rooms, identify architectural elements,
and provide a comprehensive breakdown for construction estimation.
""")

# File uploader with enhanced error handling
st.markdown("### Upload House Plan")
st.markdown("Please upload an architectural floor plan image or PDF file.")

# Use a unique key for the file uploader to ensure proper state management
uploaded_file = st.file_uploader("Choose a file", 
                                type=["jpg", "jpeg", "png", "pdf"],
                                key="house_plan_uploader", 
                                help="Supported formats: JPG, PNG, and PDF files")

# Scale input
st.markdown("### Plan Scale Settings")
scale_known = st.checkbox("I know the scale of this plan")

if scale_known:
    scale_type = st.radio("Scale format", ["Ratio (e.g., 1:50)", "Units (e.g., 1/4\" = 1')"])
    
    if scale_type == "Ratio (e.g., 1:50)":
        scale_ratio = st.text_input("Enter scale ratio (e.g., 1:50, 1:100)")
        if scale_ratio:
            try:
                parts = scale_ratio.split(':')
                scale_factor = float(parts[1]) / float(parts[0])
                st.success(f"Scale factor: {scale_factor}")
            except:
                st.error("Invalid scale format. Please use format like '1:50'")
    else:
        drawing_unit = st.selectbox("Drawing unit", ["inch", "foot", "mm", "cm", "m"])
        real_unit = st.selectbox("Real-world unit", ["foot", "meter"])
        drawing_value = st.number_input("Drawing value", min_value=0.0, step=0.1)
        real_value = st.number_input("Real-world value", min_value=0.0, step=0.1)
        
        if drawing_value > 0 and real_value > 0:
            scale_factor = real_value / drawing_value
            st.success(f"Scale factor: {scale_factor}")
else:
    st.info("Without scale information, measurements will be in pixel units or estimations will be made based on standard architectural assumptions.")
    scale_factor = None

# Process the uploaded file
if uploaded_file is not None:
    file_extension = uploaded_file.name.split('.')[-1].lower()
    
    try:
        # Display the uploaded file
        st.markdown("### Uploaded Plan")
        
        if file_extension == 'pdf':
            st.warning("PDF preview not available. Processing PDF content...")
            # Create a temporary file to process PDF
            with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{file_extension}') as tmp_file:
                tmp_file.write(uploaded_file.getvalue())
                temp_file_path = tmp_file.name
            
            # First, determine if this is a schedule document or a floor plan
            text_content = extract_text_from_pdf(temp_file_path)
            document_type = detect_document_type(text_content)
            
            if document_type == 'schedule':
                st.info("Detected a schedule-type document (door schedules, finish schedules, etc.).")
                
                # Provide additional explanation
                with st.expander("About Schedule-Type Documents"):
                    st.markdown("""
                    **Schedule-type documents** contain tables with information about doors, windows, finishes, etc., 
                    but don't contain visual floor plans that show walls and room layouts.
                    
                    For these types of documents, we use text extraction to gather information about:
                    - Doors and windows (counts, sizes, types)
                    - Rooms and room types
                    - Finishes and materials
                    
                    The measurements (square footage, wall lengths) will be estimated based on statistical 
                    averages for the number of bedrooms and other rooms detected.
                    
                    For the most accurate results, consider uploading an actual floor plan drawing.
                    """)
                
                # Process the schedule document
                with st.spinner("Extracting information from document schedules..."):
                    processed_data = process_schedule_document(temp_file_path)
            else:
                # Process as a regular floor plan PDF
                processed_data = process_pdf(temp_file_path)
            
            # Clean up the temp file right away
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
                
        else:
            # Display the image
            image = Image.open(uploaded_file)
            st.image(image, caption="Uploaded House Plan", use_column_width=True)
            
            # Process the image directly from bytes instead of from a file
            with st.spinner("Processing image..."):
                # Convert to a numpy array that OpenCV can process
                file_bytes = np.asarray(bytearray(uploaded_file.getvalue()), dtype=np.uint8)
                img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
                
                if img is None:
                    st.error("Could not read the uploaded image. Please try another image.")
                    st.stop()
                
                # Create a temporary in-memory result dictionary with the same structure
                # as would be returned by process_image
                height, width = img.shape[:2]
                
                # Create a grayscale version for processing
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                
                # Apply Gaussian blur to reduce noise
                blurred = cv2.GaussianBlur(gray, (5, 5), 0)
                
                # Apply thresholding to create a binary image
                _, binary = cv2.threshold(blurred, 200, 255, cv2.THRESH_BINARY_INV)
                
                # Find contours in the binary image
                contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                
                # Use the process_image function in memory by creating a temporary file just for this
                # Create a temporary file to process the image
                with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{file_extension}') as tmp_file:
                    cv2.imwrite(tmp_file.name, img)
                    temp_file_path = tmp_file.name
                
                processed_data = process_image(temp_file_path)
                
                # Clean up the temp file right away
                if os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)
        
        # Generate takeoff
        with st.spinner("Generating takeoff..."):
            takeoff_data = generate_takeoff(processed_data, scale_factor)
            
        # Check if this is from a schedule document (add a source field)
        is_schedule_data = False
        if "assumptions" in takeoff_data:
            for assumption in takeoff_data["assumptions"]:
                if "schedule" in assumption.lower():
                    is_schedule_data = True
                    break
        
        # Display results
        st.markdown("## Construction Takeoff Results")
        
        if is_schedule_data:
            st.info("This takeoff was generated from a schedule-type document rather than a visual floor plan, so measurements are estimated based on standard assumptions.")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("### Basic Information")
            st.write(f"**Estimated Square Footage:** {takeoff_data['square_footage']:.2f} sq ft")
            st.write(f"**Bedrooms:** {takeoff_data['bedrooms']}")
            st.write(f"**Bathrooms:** {takeoff_data['bathrooms']}")
            
            st.markdown("### Wall Measurements")
            st.write(f"**Exterior Walls:** {takeoff_data['exterior_walls']:.2f} linear ft")
            st.write(f"**Interior Walls:** {takeoff_data['interior_walls']:.2f} linear ft")
            st.write(f"**Total Wall Length:** {takeoff_data['total_walls']:.2f} linear ft")
        
        with col2:
            st.markdown("### Openings and Features")
            st.write(f"**Windows:** {takeoff_data['windows']} (Total)")
            
            # Display window details
            window_df = pd.DataFrame(takeoff_data['window_details'])
            if not window_df.empty:
                st.write("Window Details:")
                st.dataframe(window_df)
            
            st.write(f"**Doors:** {takeoff_data['doors']} (Total)")
            
            # Display door details
            door_df = pd.DataFrame(takeoff_data['door_details'])
            if not door_df.empty:
                st.write("Door Details:")
                st.dataframe(door_df)
        
        st.markdown("### Notable Features")
        features_list = takeoff_data['notable_features']
        if features_list:
            for feature in features_list:
                st.write(f"- {feature}")
        else:
            st.write("No notable features detected.")
            
        # Assumptions
        st.markdown("### Assumptions")
        for assumption in takeoff_data['assumptions']:
            st.write(f"- {assumption}")
        
        # Export options
        st.markdown("### Export Options")
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("Export Takeoff as CSV"):
                csv_data = save_takeoff_to_csv(takeoff_data)
                st.download_button(
                    label="Download CSV",
                    data=csv_data,
                    file_name="construction_takeoff.csv",
                    mime="text/csv"
                )
        
        with col2:
            # Save to database
            save_col1, save_col2 = st.columns(2)
            with save_col1:
                project_name = st.text_input("Project Name", placeholder="e.g., Smith Residence")
            with save_col2:
                takeoff_name = st.text_input("Takeoff Name", placeholder="e.g., First Floor Plan")
            
            project_description = st.text_area("Project Description (optional)", placeholder="Add details about this project...")
            
            if st.button("Save to Database"):
                if not project_name:
                    st.error("Please enter a project name")
                elif not takeoff_name:
                    st.error("Please enter a takeoff name")
                else:
                    try:
                        save_takeoff_to_db(project_name, takeoff_name, takeoff_data, project_description)
                        st.success(f"Takeoff '{takeoff_name}' saved to project '{project_name}' successfully!")
                        st.info("View your saved takeoffs in the 'Saved Projects' tab.")
                    except Exception as e:
                        st.error(f"Error saving to database: {str(e)}")
            
    except Exception as e:
        error_msg = str(e)
        st.error(f"Error processing file: {error_msg}")
        
        # Provide more helpful error messages based on the error type
        if "Could not read image file" in error_msg or "Could not read the uploaded image" in error_msg:
            st.warning("""
            **Tips for successful file upload:**
            1. Make sure the file is a valid house plan image or PDF
            2. Try converting the file to a different format (e.g., PNG or JPG)
            3. Check that the file isn't corrupted
            4. Try a different house plan image
            """)
        elif "FileNotFoundError" in error_msg:
            st.warning("""
            **File processing error:**
            There was an issue with the temporary file handling. Please try uploading again.
            """)
        elif "ValueError" in error_msg:
            st.warning("""
            **Value error:**
            There was a problem with the data in the uploaded file. Try a different floor plan.
            """)
        elif "opencv" in error_msg.lower():
            st.warning("""
            **Image processing error:**
            There was an issue analyzing the image. Try using a clearer floor plan with good contrast.
            """)
    
    # We don't need this finally block anymore since we're cleaning up files as we go
    finally:
        pass  # Files are cleaned up already within the try block
            
# Add footer
st.markdown("---")
st.markdown("*This tool provides estimations based on image analysis. Results should be verified by a professional estimator.*")
