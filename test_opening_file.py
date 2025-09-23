import rasterio
import matplotlib.pyplot as plt
import numpy as np
import tkinter as tk
from tkinter import filedialog
import os

# ====================================================================
# SCRIPT TO VIEW A GEOTIFF AND SAVE A SMOOTH, 4K UPSCALE
# ====================================================================

def geotiff_to_4k_smooth():
    """
    Opens a GeoTIFF, displays it with smooth (bicubic) upscaling, and
    provides an option to save the plot as a 4K resolution image.
    """
    # 1. OPEN A FILE SELECTION WINDOW
    # ===============================================================
    root = tk.Tk()
    root.withdraw()

    file_path = filedialog.askopenfilename(
        title="Select a GeoTIFF (.tif) file",
        filetypes=(("GeoTIFF files", "*.tif *.tiff"), ("All files", "*.*"))
    )

    if not file_path:
        print("No file selected. Exiting.")
        return

    print(f"File selected: {file_path}")

    # 2. READ AND PROCESS THE GEOTIFF FILE
    # ===============================================================
    try:
        with rasterio.open(file_path) as src:
            image_data = src.read(1).astype(float)
            nodata_value = src.nodata
            if nodata_value is not None:
                image_data[image_data == nodata_value] = np.nan

            height, width = image_data.shape
            print(f"Original data dimensions: {width}x{height}")

    except Exception as e:
        print(f"An error occurred while reading the file: {e}")
        return

    # 3. CONFIGURE VISUALIZATION
    # ===============================================================
    p2, p98 = np.nanpercentile(image_data, (2, 98))
    COLORMAP = 'viridis'
    
    print(f"\nUsing 2-98 percentile for color scale: VMIN={p2:.5e}, VMAX={p98:.5e}")

    # 4. GENERATE THE PLOT FOR PREVIEW
    # ===============================================================
    print("Generating plot preview...")
    
    FIG_SIZE_INCHES = 12
    fig, ax = plt.subplots(figsize=(FIG_SIZE_INCHES, FIG_SIZE_INCHES))

    # === CHANGE IS HERE ===
    # Using 'bicubic' interpolation for a smooth, less pixelated upscale.
    # Other options for smooth results include 'bilinear' or 'spline16'.
    im = ax.imshow(
        image_data,
        cmap=COLORMAP,
        vmin=p2,
        vmax=p98,
        interpolation='bicubic'
    )

    # --- Customize Plot Appearance ---
    ax.axis('off') # Hide the axes and border for a clean look
    
    ax.set_title(
        f"Smoothly Upscaled GeoTIFF: {os.path.basename(file_path)}",
        fontsize=14,
        pad=10
    )
    
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, shrink=0.8)
    cbar.set_label('Pixel Value', fontsize=12)
    
    plt.tight_layout()
    plt.show()

    # 5. SAVE THE PLOT AS A 4K IMAGE
    # ===============================================================
    print("Preview window closed.")
    
    save_choice = input("Do you want to save this plot as a 4K image? (y/n): ").lower().strip()

    if save_choice == 'y':
        FOUR_K_WIDTH_PIXELS = 3840
        required_dpi = FOUR_K_WIDTH_PIXELS / FIG_SIZE_INCHES
        
        # Create a new filename to reflect the smooth upscaling
        path, ext = os.path.splitext(file_path)
        output_path = f"{path}_4K_smooth.png"
        
        print(f"\nSaving 4K image to: {output_path}")
        print(f"Using DPI: {required_dpi:.2f} to achieve ~{FOUR_K_WIDTH_PIXELS}px width...")

        fig.savefig(
            output_path,
            dpi=required_dpi,
            bbox_inches='tight'
        )
        print("✅ Save complete!")
    else:
        print("Image not saved. Exiting program.")

if __name__ == '__main__':
    geotiff_to_4k_smooth()