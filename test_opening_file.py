import rasterio
import matplotlib.pyplot as plt
import numpy as np
import tkinter as tk
from tkinter import filedialog

# ====================================================================
# SCRIPT TO VIEW A GEOTIFF FILE WITH ENHANCED VISUALIZATION
# ====================================================================

# 1. OPEN A FILE SELECTION WINDOW
print("Opening file selection dialog...")
root = tk.Tk()
root.withdraw() 

file_path = filedialog.askopenfilename(
    title="Select a GeoTIFF file to view",
    filetypes=(("GeoTIFF files", "*.tif"), ("All files", "*.*"))
)

if not file_path:
    print("No file selected. Exiting the program.")
    exit()

print(f"File selected: {file_path}")

# 2. OPEN AND PROCESS THE SELECTED GEOTIFF FILE
try:
    with rasterio.open(file_path) as src:
        print("File opened successfully.")
        print(f"CRS: {src.crs}")
        
        image_data = src.read(1)
        
        nodata_value = src.nodata
        if nodata_value is not None:
            image_data[image_data == nodata_value] = np.nan
            
        # Print basic stats to help choose vmin/vmax
        print(f"Data Min: {np.nanmin(image_data):.5e}")
        print(f"Data Max: {np.nanmax(image_data):.5e}")
        print(f"Data Mean: {np.nanmean(image_data):.5e}")
        print(f"Data Std Dev: {np.nanstd(image_data):.5e}")

except Exception as e:
    print(f"An error occurred while reading the file: {e}")
    exit()

# 3. CONFIGURE VISUALIZATION PARAMETERS
# =================================================================================
# Adjust these values to make differences more apparent.
# Experiment with them based on the min/max/mean/std dev printed above!
#
# Recommendations:
# - Start with vmin around the mean or slightly above the min.
# - Set vmax to be a bit below the absolute max, or around mean + 2*std dev.
# - The S5P HCHO data often ranges from ~0 to ~0.0003.
#
# Example settings to try:
#   VMIN = 0.00005  # A threshold to ignore very low background values
#   VMAX = 0.00025 # Cap the upper range to highlight variations below the extreme peaks
#
# If you want auto-scaling, set VMIN = None and VMAX = None
# =================================================================================
VMIN = 0.00005 # Example: Values below this will be the lowest color on the map
VMAX = 0.00025 # Example: Values above this will be the highest color on the map

# Choose a colormap. Try 'viridis', 'plasma', 'magma', 'cividis', 'inferno', 'jet'
COLORMAP = 'viridis' 

# 4. PLOT THE IMAGE DATA
print("\nGenerating plot...")
fig, ax = plt.subplots(1, 1, figsize=(12, 12)) # Slightly larger figure

# Display the raster data with custom min/max and colormap
im = ax.imshow(image_data, cmap=COLORMAP, vmin=VMIN, vmax=VMAX)

cbar = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.04)
cbar.set_label('Tropospheric HCHO Column Number Density (mol/m^2)')

# Add more detailed title
title_filename = file_path.split("/")[-1]
ax.set_title(f'Weekly Median HCHO Concentration - India\n{title_filename}\n'
             f'Color Scale: {VMIN:.2e} to {VMAX:.2e}', fontsize=14)
ax.axis('off')

plt.show()

print("Plot window closed.")