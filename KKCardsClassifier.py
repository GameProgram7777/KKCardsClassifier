
import os
import shutil
from dataclasses import dataclass
from typing import Optional
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading

# 基本卡片類型 - 按照優先順序排列
CARD_TYPES = [
    "KStudio",            # 優先檢查KStudio
    "KoiKatuCharaSun",    # 接著檢查最特殊的版本
    "KoiKatuCharaSP",     # 再檢查SP版本
    "KoiKatuCharaS",      # 再檢查S版本
    "KoiKatuChara",       # 最後檢查基礎版本
    "KoiKatuClothes",
    # "AIS_Chara",
    # "AIS_Clothes",
    # "AIS_Housing",
    # "AIS_Studio",
    # "RG_Chara",
    # "EroMakeChara",
    # "EroMakeClothes",
    # "EroMakeMap",
    # "EroMakePose",
    # "EroMakeHScene",
    # "HCPChara",
    # "HCPClothes",
    # "HCChara",
    # "HCClothes"
]
@dataclass
class CardInfo:
    type: str
    has_timeline: Optional[str] = None  # "dynamic" / "static" / "none"
    duration: Optional[float] = None

class CardClassifier:
    def __init__(self, input_folder: str):
        self.input_folder = input_folder
        self.output_folder = os.path.join(input_folder, "classified")

    def check_card_type(self, file_path: str) -> CardInfo:
        try:
            with open(file_path, 'rb') as f:
                content = f.read()

            # Check if it's KStudio
            if b"KStudio" in content:
                card_info = CardInfo(type="KStudio")

                # First check for "timeline" (case-sensitive)
                if b"timeline" in content:
                    # Then check for "Timeline" to determine if it's dynamic or static
                    if b"Timeline" in content:
                        card_info.has_timeline = "dynamic"
                        # Check for duration only if it's dynamic
                        if b"duration" in content:
                            content_str = content.decode('utf-8', errors='ignore')
                            dur_pos = content_str.find("duration")
                            search_pos = dur_pos + len("duration")
                            
                            while search_pos < len(content_str):
                                if content_str[search_pos].isdigit():
                                    num_start = search_pos
                                    num_end = num_start
                                    while num_end < len(content_str) and (content_str[num_end].isdigit() or content_str[num_end] == '.'):
                                        num_end += 1
                                    try:
                                        card_info.duration = float(content_str[num_start:num_end])
                                    except ValueError:
                                        pass
                                    break
                                search_pos += 1
                    else:
                        card_info.has_timeline = "static"
                else:
                    card_info.has_timeline = "none"
                
                return card_info

            # Check other card types if not KStudio
            for base_type in CARD_TYPES[1:]:
                if base_type.encode('ascii') in content:
                    return CardInfo(type=base_type)

            return CardInfo(type="Unknown")

        except Exception as e:
            print(f"Error processing {file_path}: {str(e)}")
            return CardInfo(type="Unknown")

    def get_target_directory(self, card_info: CardInfo, base_dir: str) -> str:
        """Determine the target directory based on card info."""
        if card_info.type != "KStudio":
            return os.path.join(base_dir, card_info.type)
        
        # Handle KStudio cards
        kstudio_dir = os.path.join(base_dir, "KStudio")
        os.makedirs(kstudio_dir, exist_ok=True)

        if card_info.has_timeline == "none":
            target_dir = os.path.join(kstudio_dir, "no_timeline")
        else:
            timeline_dir = os.path.join(kstudio_dir, "has_timeline")
            os.makedirs(timeline_dir, exist_ok=True)
            
            if card_info.has_timeline == "static":
                target_dir = os.path.join(timeline_dir, "static")
            else:  # dynamic
                dynamic_dir = os.path.join(timeline_dir, "dynamic")
                os.makedirs(dynamic_dir, exist_ok=True)
                
                if card_info.duration is not None:
                    if card_info.duration > 10:
                        target_dir = os.path.join(dynamic_dir, "movie_duration_gt_10s")
                    else:
                        target_dir = os.path.join(dynamic_dir, "GIF_duration_lte_10s")
                else:
                    target_dir = dynamic_dir
            
        return target_dir

    @staticmethod
    def unique_destination(target_dir: str, filename: str) -> str:
        """Return a destination path that doesn't overwrite an existing file."""
        dest = os.path.join(target_dir, filename)
        if not os.path.exists(dest):
            return dest
        stem, ext = os.path.splitext(filename)
        counter = 1
        while True:
            dest = os.path.join(target_dir, f"{stem} ({counter}){ext}")
            if not os.path.exists(dest):
                return dest
            counter += 1

    def classify_files(self, update_progress=None, update_status=None):
        """Classifies files into different categories.

        Returns False when there is nothing to classify.
        """
        # Collect files first, skipping the output folder itself
        # (compare real paths instead of substring matching, so an input
        # folder whose name happens to contain "classified" still works)
        output_abs = os.path.abspath(self.output_folder)
        pending = []
        for root, dirs, files in os.walk(self.input_folder):
            if os.path.abspath(root) == output_abs:
                dirs[:] = []
                continue
            pending.extend(os.path.join(root, file) for file in files)

        total_files = len(pending)
        if total_files == 0:
            return False

        os.makedirs(self.output_folder, exist_ok=True)

        for processed_files, file_path in enumerate(pending, start=1):
            file = os.path.basename(file_path)

            if update_status:
                update_status(f"Processing: {file}")

            # Check if file is a PNG (case-insensitive)
            if not file.lower().endswith('.png'):
                target_dir = os.path.join(self.output_folder, "not_png")
            else:
                card_info = self.check_card_type(file_path)

                if card_info.type == "Unknown":
                    target_dir = os.path.join(self.output_folder, "Unknown_cards")
                else:
                    target_dir = self.get_target_directory(card_info, self.output_folder)

            os.makedirs(target_dir, exist_ok=True)
            shutil.move(file_path, self.unique_destination(target_dir, file))

            if update_progress:
                update_progress(int(processed_files / total_files * 100))

        if update_status:
            update_status("Classification complete!")
        return True


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.input_folder = ""
        self.setup_ui()

    def setup_ui(self):
        self.title("KK Cards Classifier")
        self.geometry("500x200")

        # 移除預設的邊框和填充
        style = ttk.Style()
        style.configure("TFrame", background="white")
        style.configure("TButton", padding=0)
        style.configure("TLabel", background="white")

        main_frame = ttk.Frame(self)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # Folder selection
        self.folder_label = ttk.Label(main_frame, text="Selected folder: ")
        self.folder_label.pack(fill="x")
        
        ttk.Button(main_frame, text="Select Folder", 
                  command=self.select_folder).pack(fill="x", pady=(5,10))

        # Progress
        self.progress_var = tk.DoubleVar()
        self.progress = ttk.Progressbar(main_frame, variable=self.progress_var, 
                                      maximum=100)
        self.progress.pack(fill="x", pady=(0,5))
        
        self.status_label = ttk.Label(main_frame, text="")
        self.status_label.pack(fill="x")

        # Start button
        self.start_button = ttk.Button(main_frame, text="Start Classification", 
                                     command=self.start_classification)
        self.start_button.pack(pady=(10,0))

    def select_folder(self):
        folder = filedialog.askdirectory(title="Select Input Folder")
        if folder:
            self.input_folder = folder
            self.folder_label.config(text=f"Selected folder: {folder}")

    # 這兩個 callback 會從 worker thread 被呼叫，tkinter 非執行緒安全，
    # 一律用 after() 把 UI 更新排回主執行緒
    def update_progress(self, value):
        self.after(0, lambda: self.progress_var.set(value))

    def update_status(self, text):
        self.after(0, lambda: self.status_label.config(text=text))

    def start_classification(self):
        if not self.input_folder:
            messagebox.showerror("Error", "Please select a folder first!")
            return

        self.start_button.config(state="disabled")
        self.progress_var.set(0)
        self.status_label.config(text="Processing...")

        classifier = CardClassifier(self.input_folder)
        
        def classify_thread():
            try:
                success = classifier.classify_files(self.update_progress, self.update_status)
                self.after(0, lambda: self.on_classification_done(success))
            except Exception as e:
                self.after(0, lambda: self.on_classification_error(str(e)))

        thread = threading.Thread(target=classify_thread)
        thread.daemon = True
        thread.start()

    def on_classification_done(self, success):
        if success:
            self.status_label.config(text="Classification complete!")
            messagebox.showinfo("Complete", "Classification complete!")
        else:
            self.status_label.config(text="No files found!")
            messagebox.showinfo("No Files", "No files found in the selected folder!")
        self.start_button.config(state="normal")

    def on_classification_error(self, message):
        self.status_label.config(text="Error!")
        messagebox.showerror("Error", f"Classification failed: {message}")
        self.start_button.config(state="normal")
def main():
    app = App()
    app.mainloop()

if __name__ == "__main__":
    main()