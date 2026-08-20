import time
import numpy as np
import cv2
from picamera2 import Picamera2
from tof_sensor import TOFSensor  # Replace with the actual TOF sensor library

# Initialize Picamera2 and TOF sensor
picam2 = Picamera2()
tof_sensor = TOFSensor()

# Configure the camera
camera_config = picam2.create_preview_configuration(main={"size": (1920, 1080)})
picam2.configure(camera_config)
picam2.start()

# Parameters
lens_positions = np.arange(0, 15.2, 0.2)  # 0 to 15 with step 0.2
center_crop_size = 400  # Center 400x400 pixels
preview_crop_size = 1000  # Crop size for preview window
log_file = "sharpness_logs.txt"
summary_file = "summary_logs.txt"
max_sharpness_file = "max_sharpness_logs.txt"

def calculate_sharpness(image):
    """Calculate sharpness using the variance of the Laplacian."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return cv2.Laplacian(gray, cv2.CV_64F).var()

def capture_and_measure_sharpness():
    """Capture an image and measure the sharpness of the center crop."""
    frame = picam2.capture_array()
    h, w, _ = frame.shape
    crop = frame[h//2 - center_crop_size//2 : h//2 + center_crop_size//2,
                 w//2 - center_crop_size//2 : w//2 + center_crop_size//2]
    sharpness = calculate_sharpness(crop)
    return sharpness, crop

def show_preview(distance_mm, cropped):
    """
    Show the 1000×1000 cropped area in a window, overlaying the distance text.
    """
    h, w, _ = cropped.shape
    # Resize cropped image for preview
    preview_frame = cv2.resize(cropped, (preview_crop_size, preview_crop_size))
    text = f"TOF: {distance_mm:.1f} mm"
    cv2.putText(preview_frame, text, (30, 50),
                cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 255, 0), 2)
    cv2.imshow("Cropped Preview (1000x1000)", preview_frame)
    cv2.waitKey(1)

def main():
    with open(log_file, "w") as log, open(max_sharpness_file, "a") as max_log:
        cycle_results = []
        max_sharpness_results = []

        # Forward Cycle
        for lens_position in lens_positions:
            # Adjust lens position using Picamera2 control
            picam2.set_controls({"LensPosition": lens_position})
            time.sleep(0.2)  # 100ms delay

            distance = tof_sensor.get_distance()  # Get the distance from the TOF sensor
            sharpness, cropped_frame = capture_and_measure_sharpness()

            # Show preview
            show_preview(distance, cropped_frame)

            # Log sharpness, distance, and lens position
            log_entry = f"Lens Position: {lens_position:.1f}, Distance: {distance:.2f}, Sharpness: {sharpness:.2f}\n"
            log.write(log_entry)
            print(log_entry.strip())

            cycle_results.append(("Forward", distance, lens_position, sharpness))

        print("Adjust height......")
        time.sleep(10)
        # Backward Cycle
        for lens_position in reversed(lens_positions):
            # Adjust lens position using Picamera2 control
            picam2.set_controls({"LensPosition": lens_position})
            time.sleep(0.2)  # 100ms delay

            distance = tof_sensor.get_distance()  # Get the distance from the TOF sensor
            sharpness, cropped_frame = capture_and_measure_sharpness()

            # Show preview
            show_preview(distance, cropped_frame)

            # Log sharpness, distance, and lens position
            log_entry = f"Lens Position: {lens_position:.1f}, Distance: {distance:.2f}, Sharpness: {sharpness:.2f}\n"
            log.write(log_entry)
            print(log_entry.strip())

            cycle_results.append(("Backward", distance, lens_position, sharpness))

        # Find max sharpness for each cycle
        for cycle in ["Forward", "Backward"]:
            cycle_data = [res for res in cycle_results if res[0] == cycle]
            if cycle_data:
                best_entry = max(cycle_data, key=lambda x: x[3])  # Max sharpness
                max_sharpness_results.append(best_entry)
                max_log_entry = f"Cycle: {cycle}, Distance: {best_entry[1]:.2f}, Lens Position: {best_entry[2]:.1f}, Max Sharpness: {best_entry[3]:.2f}\n"
                max_log.write(max_log_entry)
                print(max_log_entry.strip())

        # Analyze results
        results_by_distance = {}
        for _, distance, lens_position, sharpness in cycle_results:
            avg_distance = round(distance, 2)
            if avg_distance not in results_by_distance:
                results_by_distance[avg_distance] = []
            results_by_distance[avg_distance].append((lens_position, sharpness))

        # Generate summary log and LUT
        with open(summary_file, "w") as summary:
            summary.write("Distance vs Lens Position with Max Sharpness\n")
            for distance, measurements in results_by_distance.items():
                best_lens_position, best_sharpness = max(measurements, key=lambda x: x[1])
                summary.write(f"Distance: {distance:.2f}, Lens Position: {best_lens_position:.1f}, Max Sharpness: {best_sharpness:.2f}\n")

        print("Forward and backward cycles completed. Logs saved.")

    # Delay for manual adjustment
    print("Adjust the distance. Waiting for 7 seconds...")
    time.sleep(7)

if __name__ == "__main__":
    try:
        while True:
            main()
    except KeyboardInterrupt:
        print("Script terminated.")
    finally:
        picam2.stop()
        cv2.destroyAllWindows()
