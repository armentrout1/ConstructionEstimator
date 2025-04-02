import os
import json
import time
import random
import logging
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, ForeignKey, Table
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from dotenv import load_dotenv

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Get database URL from environment variable
DATABASE_URL = os.getenv("DATABASE_URL")

# Create SQLAlchemy engine with connection pool settings
# and better handling of disconnects
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,  # Test connections before using them
    pool_recycle=3600,   # Recycle connections after an hour
    connect_args={
        "sslmode": "prefer",  # Use SSL if available, but don't require it
        "connect_timeout": 10,  # Connection timeout in seconds
    }
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Project(Base):
    """Project model to store information about each takeoff project"""
    __tablename__ = "projects"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    date_created = Column(DateTime, default=datetime.utcnow)
    date_modified = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship to Takeoff
    takeoffs = relationship("Takeoff", back_populates="project", cascade="all, delete-orphan")

class Takeoff(Base):
    """Takeoff model to store the construction takeoff data"""
    __tablename__ = "takeoffs"
    
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"))
    name = Column(String(255), nullable=False)
    date_created = Column(DateTime, default=datetime.utcnow)
    
    # Basic information
    square_footage = Column(Float, nullable=False)
    bedrooms = Column(Integer, nullable=False)
    bathrooms = Column(Integer, nullable=False)
    
    # Wall measurements
    exterior_walls = Column(Float, nullable=False)
    interior_walls = Column(Float, nullable=False)
    total_walls = Column(Float, nullable=False)
    
    # Openings counts
    windows = Column(Integer, nullable=False)
    doors = Column(Integer, nullable=False)
    
    # JSON fields for complex data
    window_details = Column(Text, nullable=True)  # Stored as JSON
    door_details = Column(Text, nullable=True)    # Stored as JSON
    notable_features = Column(Text, nullable=True)  # Stored as JSON
    assumptions = Column(Text, nullable=True)     # Stored as JSON
    
    # Relationship to Project
    project = relationship("Project", back_populates="takeoffs")
    
    def set_window_details(self, window_details):
        """Convert window details list to JSON string"""
        self.window_details = json.dumps(window_details)
    
    def get_window_details(self):
        """Convert JSON string to window details list"""
        if not self.window_details:
            return []
        return json.loads(self.window_details)
    
    def set_door_details(self, door_details):
        """Convert door details list to JSON string"""
        self.door_details = json.dumps(door_details)
    
    def get_door_details(self):
        """Convert JSON string to door details list"""
        if not self.door_details:
            return []
        return json.loads(self.door_details)
    
    def set_notable_features(self, notable_features):
        """Convert notable features list to JSON string"""
        self.notable_features = json.dumps(notable_features)
    
    def get_notable_features(self):
        """Convert JSON string to notable features list"""
        if not self.notable_features:
            return []
        return json.loads(self.notable_features)
    
    def set_assumptions(self, assumptions):
        """Convert assumptions list to JSON string"""
        self.assumptions = json.dumps(assumptions)
    
    def get_assumptions(self):
        """Convert JSON string to assumptions list"""
        if not self.assumptions:
            return []
        return json.loads(self.assumptions)

# Create all tables in the database
def init_db():
    Base.metadata.create_all(bind=engine)

# Get a new database session
def get_db():
    db = SessionLocal()
    try:
        return db
    finally:
        db.close()

# Function to save takeoff data to the database
def save_takeoff_to_db(project_name, takeoff_name, takeoff_data, project_description=None):
    """
    Save takeoff data to the database
    
    Args:
        project_name (str): The name of the project
        takeoff_name (str): The name of the takeoff
        takeoff_data (dict): The takeoff data
        project_description (str, optional): Description of the project
    
    Returns:
        Takeoff: The saved takeoff object
    """
    def _save_takeoff():
        db = get_db()
        try:
            # Check if project exists, create if not
            project = db.query(Project).filter(Project.name == project_name).first()
            if not project:
                project = Project(name=project_name, description=project_description)
                db.add(project)
                db.commit()
                db.refresh(project)
            
            # Convert any NumPy values to standard Python types
            # This is necessary because SQLAlchemy/PostgreSQL can't handle NumPy types directly
            cleaned_data = {}
            for key, value in takeoff_data.items():
                # Check if it's a NumPy type and convert to native Python type
                if hasattr(value, 'dtype') and hasattr(value, 'item'):  # NumPy scalar type check
                    cleaned_data[key] = value.item()  # Convert NumPy scalar to Python scalar
                elif key in ['exterior_walls', 'interior_walls', 'total_walls', 'square_footage'] and value is not None:
                    # Ensure these are converted to float
                    try:
                        cleaned_data[key] = float(value)
                    except (ValueError, TypeError):
                        # If conversion fails, use a default value
                        cleaned_data[key] = 0.0
                        logger.warning(f"Could not convert {key}={value} to float, using 0.0")
                else:
                    cleaned_data[key] = value
            
            # Create takeoff with cleaned data
            takeoff = Takeoff(
                project_id=project.id,
                name=takeoff_name,
                square_footage=cleaned_data.get('square_footage', 0),
                bedrooms=cleaned_data.get('bedrooms', 0),
                bathrooms=cleaned_data.get('bathrooms', 0),
                exterior_walls=cleaned_data.get('exterior_walls', 0),
                interior_walls=cleaned_data.get('interior_walls', 0),
                total_walls=cleaned_data.get('total_walls', 0),
                windows=cleaned_data.get('windows', 0),
                doors=cleaned_data.get('doors', 0)
            )
            
            # Set complex data
            takeoff.set_window_details(cleaned_data.get('window_details', []))
            takeoff.set_door_details(cleaned_data.get('door_details', []))
            takeoff.set_notable_features(cleaned_data.get('notable_features', []))
            takeoff.set_assumptions(cleaned_data.get('assumptions', []))
            
            # Save to database
            db.add(takeoff)
            db.commit()
            db.refresh(takeoff)
            
            return takeoff
        except Exception as e:
            db.rollback()
            logger.error(f"Error saving takeoff: {str(e)}")
            raise
        finally:
            db.close()
    
    return db_retry(_save_takeoff)

# Helper function for database retries
def db_retry(func, max_retries=3, retry_delay=1):
    """
    Retry a database function in case of connection errors
    
    Args:
        func: The function to retry
        max_retries: Maximum number of retry attempts
        retry_delay: Initial delay between retries (in seconds)
    
    Returns:
        The result of the function call
    
    Raises:
        SQLAlchemyError: If all retry attempts fail
    """
    retries = 0
    while True:
        try:
            return func()
        except OperationalError as e:
            if "SSL connection has been closed" in str(e) or "connection closed" in str(e):
                retries += 1
                if retries <= max_retries:
                    # Exponential backoff with jitter
                    sleep_time = retry_delay * (2 ** (retries - 1)) + (random.random() * retry_delay)
                    logger.warning(f"Database connection error, retrying in {sleep_time:.2f} seconds... (Attempt {retries}/{max_retries})")
                    time.sleep(sleep_time)
                    continue
            logger.error(f"Database error: {str(e)}")
            raise

# Function to get all projects
def get_all_projects():
    """Get all projects from the database"""
    def _get_projects():
        db = get_db()
        try:
            return db.query(Project).all()
        finally:
            db.close()
    
    return db_retry(_get_projects)

# Function to get a project by ID
def get_project(project_id):
    """Get a project by ID"""
    def _get_project():
        db = get_db()
        try:
            return db.query(Project).filter(Project.id == project_id).first()
        finally:
            db.close()
    
    return db_retry(_get_project)

# Function to get all takeoffs for a project
def get_project_takeoffs(project_id):
    """Get all takeoffs for a project"""
    def _get_takeoffs():
        db = get_db()
        try:
            return db.query(Takeoff).filter(Takeoff.project_id == project_id).all()
        finally:
            db.close()
    
    return db_retry(_get_takeoffs)

# Function to get a takeoff by ID
def get_takeoff(takeoff_id):
    """Get a takeoff by ID"""
    def _get_takeoff():
        db = get_db()
        try:
            return db.query(Takeoff).filter(Takeoff.id == takeoff_id).first()
        finally:
            db.close()
    
    return db_retry(_get_takeoff)

# Function to delete a takeoff
def delete_takeoff(takeoff_id):
    """Delete a takeoff"""
    def _delete_takeoff():
        db = get_db()
        try:
            takeoff = db.query(Takeoff).filter(Takeoff.id == takeoff_id).first()
            if takeoff:
                db.delete(takeoff)
                db.commit()
                return True
            return False
        except Exception as e:
            db.rollback()
            logger.error(f"Error deleting takeoff: {str(e)}")
            raise
        finally:
            db.close()
    
    return db_retry(_delete_takeoff)

# Function to convert a takeoff object to a dictionary
def takeoff_to_dict(takeoff):
    """
    Convert a takeoff object to a dictionary
    
    Args:
        takeoff (Takeoff): The takeoff object
    
    Returns:
        dict: The takeoff data as a dictionary
    """
    return {
        'id': takeoff.id,
        'project_id': takeoff.project_id,
        'name': takeoff.name,
        'date_created': takeoff.date_created.isoformat(),
        'square_footage': takeoff.square_footage,
        'bedrooms': takeoff.bedrooms,
        'bathrooms': takeoff.bathrooms,
        'exterior_walls': takeoff.exterior_walls,
        'interior_walls': takeoff.interior_walls,
        'total_walls': takeoff.total_walls,
        'windows': takeoff.windows,
        'doors': takeoff.doors,
        'window_details': takeoff.get_window_details(),
        'door_details': takeoff.get_door_details(),
        'notable_features': takeoff.get_notable_features(),
        'assumptions': takeoff.get_assumptions()
    }

# Initialize the database if not already done
init_db()