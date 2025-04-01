import streamlit as st
import os
import tempfile
from PIL import Image
import io
import pandas as pd

from image_processor import process_image, process_pdf
from takeoff_generator import generate_takeoff
from utils import save_takeoff_to_csv

# Set page configuration
st.set_page_config(
    page_title="Construction Takeoff Generator",
    page_icon="🏗️",
    layout="wide"
)

# App title and description
st.title("Construction Takeoff Generator")
st.markdown("""
Upload house plan images or PDFs to generate a detailed construction takeoff.
This tool analyzes floor plans to estimate square footage, count rooms, identify architectural elements,
and provide a comprehensive breakdown for construction estimation.
""")

# File uploader
uploaded_file = st.file_uploader("Upload a house plan (Image or PDF)", 
                                type=["jpg", "jpeg", "png", "pdf"])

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
    
    # Create a temporary file to process
    with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{file_extension}') as tmp_file:
        tmp_file.write(uploaded_file.getvalue())
        temp_file_path = tmp_file.name
    
    try:
        # Display the uploaded file
        st.markdown("### Uploaded Plan")
        if file_extension == 'pdf':
            st.warning("PDF preview not available. Processing PDF content...")
            processed_data = process_pdf(temp_file_path)
        else:
            # Display the image
            image = Image.open(uploaded_file)
            st.image(image, caption="Uploaded House Plan", use_column_width=True)
            
            # Process the image
            with st.spinner("Processing image..."):
                processed_data = process_image(temp_file_path)
        
        # Generate takeoff
        with st.spinner("Generating takeoff..."):
            takeoff_data = generate_takeoff(processed_data, scale_factor)
        
        # Display results
        st.markdown("## Construction Takeoff Results")
        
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
        if st.button("Export Takeoff as CSV"):
            csv_data = save_takeoff_to_csv(takeoff_data)
            st.download_button(
                label="Download CSV",
                data=csv_data,
                file_name="construction_takeoff.csv",
                mime="text/csv"
            )
            
    except Exception as e:
        st.error(f"Error processing file: {str(e)}")
    
    # Clean up the temp file
    finally:
        if os.path.exists(temp_file_path):
            os.unlink(temp_file_path)
            
# Add footer
st.markdown("---")
st.markdown("*This tool provides estimations based on image analysis. Results should be verified by a professional estimator.*")
