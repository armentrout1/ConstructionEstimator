import streamlit as st
import pandas as pd
from datetime import datetime
from database import (
    get_all_projects, 
    get_project, 
    get_project_takeoffs,
    get_takeoff,
    takeoff_to_dict,
    delete_takeoff
)
from utils import save_takeoff_to_csv

def show_projects_page():
    """Display the projects page with saved takeoffs"""
    st.title("Saved Takeoff Projects")
    
    try:
        # Get all projects from the database
        projects = get_all_projects()
        
        if not projects:
            st.info("No projects saved yet. Generate a takeoff and save it to create a project.")
            return
    except Exception as e:
        st.error(f"Error retrieving projects: {str(e)}")
        st.warning("Please try again later. There was an issue connecting to the database.")
        return
    
    # Display projects in an expandable format
    for project in projects:
        with st.expander(f"Project: {project.name}"):
            st.write(f"**Description:** {project.description or 'No description'}")
            st.write(f"**Created:** {project.date_created.strftime('%Y-%m-%d %H:%M')}")
            st.write(f"**Last Modified:** {project.date_modified.strftime('%Y-%m-%d %H:%M')}")
            
            # Get takeoffs for this project
            takeoffs = get_project_takeoffs(project.id)
            
            if not takeoffs:
                st.info("No takeoffs saved for this project.")
            else:
                # Create a table of takeoffs
                takeoff_data = []
                for takeoff in takeoffs:
                    takeoff_data.append({
                        "ID": takeoff.id,
                        "Name": takeoff.name,
                        "Date": takeoff.date_created.strftime('%Y-%m-%d'),
                        "Square Footage": f"{takeoff.square_footage:.2f} sq ft",
                        "Bedrooms": takeoff.bedrooms,
                        "Bathrooms": takeoff.bathrooms,
                    })
                
                if takeoff_data:
                    df = pd.DataFrame(takeoff_data)
                    st.dataframe(df)
                    
                    # Select a takeoff to view
                    selected_takeoff_id = st.selectbox(
                        "Select a takeoff to view details", 
                        options=[t["ID"] for t in takeoff_data],
                        format_func=lambda x: next((t["Name"] for t in takeoff_data if t["ID"] == x), ""),
                        key=f"select_takeoff_{project.id}"
                    )
                    
                    if selected_takeoff_id:
                        display_takeoff_details(selected_takeoff_id)

def display_takeoff_details(takeoff_id):
    """Display detailed information for a selected takeoff"""
    try:
        takeoff = get_takeoff(takeoff_id)
        
        if not takeoff:
            st.error("Takeoff not found.")
            return
    except Exception as e:
        st.error(f"Error retrieving takeoff details: {str(e)}")
        st.warning("Please try again later. There was an issue connecting to the database.")
        return
    
    # Convert to dictionary for easier handling
    takeoff_dict = takeoff_to_dict(takeoff)
    
    st.markdown("## Takeoff Details")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### Basic Information")
        st.write(f"**Estimated Square Footage:** {takeoff_dict['square_footage']:.2f} sq ft")
        st.write(f"**Bedrooms:** {takeoff_dict['bedrooms']}")
        st.write(f"**Bathrooms:** {takeoff_dict['bathrooms']}")
        
        st.markdown("### Wall Measurements")
        st.write(f"**Exterior Walls:** {takeoff_dict['exterior_walls']:.2f} linear ft")
        st.write(f"**Interior Walls:** {takeoff_dict['interior_walls']:.2f} linear ft")
        st.write(f"**Total Wall Length:** {takeoff_dict['total_walls']:.2f} linear ft")
    
    with col2:
        st.markdown("### Openings and Features")
        st.write(f"**Windows:** {takeoff_dict['windows']} (Total)")
        
        # Display window details
        window_details = takeoff_dict['window_details']
        if window_details:
            st.write("Window Details:")
            window_df = pd.DataFrame(window_details)
            st.dataframe(window_df)
        
        st.write(f"**Doors:** {takeoff_dict['doors']} (Total)")
        
        # Display door details
        door_details = takeoff_dict['door_details']
        if door_details:
            st.write("Door Details:")
            door_df = pd.DataFrame(door_details)
            st.dataframe(door_df)
    
    st.markdown("### Notable Features")
    features_list = takeoff_dict['notable_features']
    if features_list:
        for feature in features_list:
            st.write(f"- {feature}")
    else:
        st.write("No notable features detected.")
        
    # Assumptions
    st.markdown("### Assumptions")
    assumptions_list = takeoff_dict['assumptions']
    if assumptions_list:
        for assumption in assumptions_list:
            st.write(f"- {assumption}")
    
    # Export options
    st.markdown("### Export Options")
    export_col1, export_col2 = st.columns(2)
    
    with export_col1:
        if st.button("Export Takeoff as CSV", key=f"export_csv_{takeoff_id}"):
            csv_data = save_takeoff_to_csv(takeoff_dict)
            st.download_button(
                label="Download CSV",
                data=csv_data,
                file_name=f"takeoff_{takeoff_id}_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                key=f"download_csv_{takeoff_id}"
            )
    
    with export_col2:
        if st.button("Delete Takeoff", key=f"delete_{takeoff_id}"):
            if delete_takeoff(takeoff_id):
                st.success("Takeoff deleted successfully.")
                st.rerun()
            else:
                st.error("Failed to delete takeoff.")