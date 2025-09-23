import ee
import time

# ====================================================================================
# Configuration
# ====================================================================================

# IMPORTANT: Replace with your actual Google Cloud Project ID.
GCP_PROJECT_ID = 'continual-grin-449916-p5' # Please enter your GCP Project ID

# Define parameters for the data export
START_DATE = '2018-01-01'
END_DATE = '2024-12-31'
TIME_STEP_DAYS = 7
# MODIFIED: Changed output folder name to reflect the new AOI (India)
OUTPUT_FOLDER = 'HCHO_India_2018-2024_WeeklyMedian_new'
SCALE = 4000  # 5km resolution is more appropriate for a national scale

# ====================================================================================
# Initialization
# ====================================================================================
try:
    ee.Initialize(project=GCP_PROJECT_ID)
    print("Google Earth Engine initialized successfully.")
except ee.ee_exception.EEException as e:
    print(f"Error initializing Earth Engine: {e}")
    print("Please ensure you have authenticated and your project ID is correct.")
    exit()

# ====================================================================================
# Server-Side Processing: Find all valid start dates
# ====================================================================================
print("Requesting list of valid weeks from the server. This may take a moment...")

# MODIFIED: Define the Area of Interest (AOI) as all of India.
# We use the GAUL Level 0 administrative boundaries dataset to select India.
admin_boundaries = ee.FeatureCollection("FAO/GAUL/2015/level0")
india_boundary = admin_boundaries.filter(ee.Filter.eq('ADM0_NAME', 'India'))
region = india_boundary.geometry()

# Load the base S5P Formaldehyde dataset and filter it by the new India bounds
s5pCollection = (
    ee.ImageCollection('COPERNICUS/S5P/OFFL/L3_HCHO')
    .select('tropospheric_HCHO_column_number_density')
    .filterBounds(region) # MODIFIED: Using 'region' (India) to filter the collection
)

# Generate a list of all potential start dates
dates = ee.List.sequence(
  ee.Date(START_DATE).millis(),
  ee.Date(END_DATE).millis(),
  ee.Number(TIME_STEP_DAYS).multiply(24 * 60 * 60 * 1000)
)

# Map over the dates, returning an image for weeks with data, or null for empty weeks.
def check_for_data(dateMillis):
    start = ee.Date(dateMillis)
    end = start.advance(TIME_STEP_DAYS, 'day')
    weeklySubCollection = s5pCollection.filterDate(start, end)
    size = weeklySubCollection.size()
    # If size > 0, return a simple object with the timestamp, otherwise return null
    return ee.Algorithms.If(
        size.gt(0),
        ee.Feature(None, {'system:time_start': start.millis()}),
        None
    )

# Get a list of features or nulls
weeklyItemsOrNulls = dates.map(check_for_data)

# Remove any nulls to get a clean list of features for valid weeks
validWeeklyFeatures = ee.FeatureCollection(weeklyItemsOrNulls).filter(ee.Filter.notNull(['system:time_start']))

# Extract just the 'system:time_start' property from each valid feature
validStartTimes = validWeeklyFeatures.aggregate_array('system:time_start')

# Use .getInfo() to bring ONLY the list of valid timestamps to your computer
client_time_list = validStartTimes.getInfo()

# ====================================================================================
# Client-Side Processing: Loop and Export
# ====================================================================================
total_tasks = len(client_time_list)
print(f"Server has identified {total_tasks} valid weeks with data for India.")
print("Starting to create and launch export tasks...")

# Loop through the list of timestamps and create an export task for each
for i, time_start_ms in enumerate(client_time_list):
    # --- For each date, re-create the specific computation ---

    # a. Re-create the server-side ee.Date objects for this week.
    start = ee.Date(time_start_ms)
    end = start.advance(TIME_STEP_DAYS, 'day')

    # b. Re-compute the median for ONLY this specific week.
    imageForExport = s5pCollection.filterDate(start, end).median()

    # c. Create the filename using the date string.
    date_string = start.format('YYYY-MM-dd').getInfo()
    # MODIFIED: Changed file name to reflect the new AOI (India)
    file_name = f'HCHO_India_7DayMedian_{date_string}'

    # d. Define the export task configuration.
    task = ee.batch.Export.image.toDrive(
        # MODIFIED: Clipping the final image to the India boundary
        image=imageForExport.clip(india_boundary),
        description=file_name,
        folder=OUTPUT_FOLDER,
        fileNamePrefix=file_name,
        scale=SCALE,
        region=region
    )

    # e. Start the task.
    task.start()

    print(f"({i+1}/{total_tasks}) Task started: {file_name}")

print("\nAll export tasks have been successfully started.")
print(f"Check the 'Tasks' tab in the GEE Code Editor or your Google Drive folder '{OUTPUT_FOLDER}' to monitor progress.")