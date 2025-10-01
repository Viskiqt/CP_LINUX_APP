#!/usr/bin/env python3
"""
ESP32 Serial Monitor and Flasher
A native Linux application for serial communication and ESP32 flashing
"""

import sys
import serial
import serial.tools.list_ports
import subprocess
import os
import re
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QTextEdit, QLineEdit,
                             QComboBox, QLabel, QFileDialog, QGroupBox, QMessageBox, QCheckBox)
from PyQt5.QtCore import QThread, pyqtSignal, Qt
from PyQt5.QtGui import QFont, QTextCursor, QIcon

class SerialReaderThread(QThread):
    """Thread for reading serial data without blocking the GUI"""
    data_received = pyqtSignal(str)

    # ANSI escape code pattern - matches ESC[ sequences and standalone ESC codes
    ANSI_ESCAPE = re.compile(r'\x1B(?:\[[0-9;]*[mGKHJABCDEFnsuhl]|[@-Z\\-_])')

    def __init__(self, serial_port):
        super().__init__()
        self.serial_port = serial_port
        self.running = True

    def run(self):
        while self.running:
            try:
                if self.serial_port and self.serial_port.is_open and self.serial_port.in_waiting:
                    data = self.serial_port.read(self.serial_port.in_waiting)
                    text = data.decode('utf-8', errors='replace')
                    # Strip ANSI escape codes (ESC[ format)
                    text = self.ANSI_ESCAPE.sub('', text)
                    # Also strip literal [0m, [0;32m style codes that appear as text
                    text = re.sub(r'\[0;?\d*m', '', text)
                    if self.running:  # Check again before emitting
                        self.data_received.emit(text)
            except Exception as e:
                if self.running:
                    self.data_received.emit(f"\nRead error: {str(e)}\n")
                break
            # Small sleep to prevent CPU spinning
            self.msleep(10)

    def stop(self):
        self.running = False


class TerminalPopup(QMainWindow):
    """Popup window for terminal output"""
    def __init__(self, parent_app):
        super().__init__()
        self.parent_app = parent_app
        self.autoscroll_enabled = True
        self.setWindowTitle('CP Tool - Terminal Output')
        self.setGeometry(150, 150, 1000, 600)

        # Make window independent and resizable
        self.setWindowFlags(Qt.Window)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        # Text display
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setStyleSheet("""
            QTextEdit {
                background-color: #1e1e1e;
                color: #00ff00;
                font-family: 'Courier New', monospace;
                font-size: 12pt;
            }
        """)
        layout.addWidget(self.text_edit)

        # Input controls
        input_layout = QHBoxLayout()
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Type command and press Enter...")
        self.input_field.returnPressed.connect(self.send_command)
        input_layout.addWidget(self.input_field)

        send_btn = QPushButton("Send")
        send_btn.clicked.connect(self.send_command)
        input_layout.addWidget(send_btn)

        layout.addLayout(input_layout)

        # Buttons
        button_layout = QHBoxLayout()

        copy_btn = QPushButton("📋 Copy All")
        copy_btn.clicked.connect(self.copy_all)
        button_layout.addWidget(copy_btn)

        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self.text_edit.clear)
        button_layout.addWidget(clear_btn)

        button_layout.addWidget(QLabel("Font Size:"))
        self.font_size_combo = QComboBox()
        self.font_size_combo.addItems(['8', '9', '10', '11', '12', '14', '16', '18', '20', '24'])
        self.font_size_combo.setCurrentText('12')
        self.font_size_combo.currentTextChanged.connect(self.change_font_size)
        button_layout.addWidget(self.font_size_combo)

        self.autoscroll_checkbox = QCheckBox("Auto-scroll")
        self.autoscroll_checkbox.setChecked(True)
        self.autoscroll_checkbox.stateChanged.connect(self.toggle_autoscroll)
        button_layout.addWidget(self.autoscroll_checkbox)

        button_layout.addStretch()

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

        # Copy current content
        self.update_content()

    def closeEvent(self, event):
        """Handle popup window close"""
        event.accept()
        self.deleteLater()

    def toggle_autoscroll(self, state):
        """Toggle auto-scroll on/off"""
        self.autoscroll_enabled = (state == 2)  # Qt.Checked == 2

    def change_font_size(self, size):
        """Change the font size of the output display"""
        self.text_edit.setStyleSheet(f"""
            QTextEdit {{
                background-color: #1e1e1e;
                color: #00ff00;
                font-family: 'Courier New', monospace;
                font-size: {size}pt;
            }}
        """)

    def update_content(self):
        """Update content from parent"""
        if self.parent_app and self.parent_app.output_text:
            self.text_edit.setPlainText(self.parent_app.output_text.toPlainText())
            # Scroll to bottom
            self.text_edit.moveCursor(QTextCursor.End)

    def send_command(self):
        """Send command through parent's serial port"""
        if self.parent_app and self.parent_app.serial_port and self.parent_app.serial_port.is_open:
            command = self.input_field.text()
            if command:
                try:
                    self.parent_app.serial_port.write((command + '\n').encode('utf-8'))
                    self.input_field.clear()
                except Exception as e:
                    self.parent_app.append_output(f"Send error: {str(e)}\n")

    def copy_all(self):
        """Copy all text to clipboard"""
        QApplication.clipboard().setText(self.text_edit.toPlainText())


class ESP32FlasherApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.serial_port = None
        self.reader_thread = None
        self.bootloader_file = None
        self.partition_file = None
        self.ota_file = None
        self.firmware_file = None
        self.firmware_version = "Unknown"
        self.serial_number = "Unknown"
        self.popup_window = None
        self.autoscroll_enabled = True

        self.init_ui()
    
    def init_ui(self):
        self.setWindowTitle('CP Tool')
        self.setGeometry(100, 100, 1200, 700)

        # Set WM_CLASS for proper window grouping
        self.setProperty("applicationName", "cp-tool")

        # Set window icon
        icon_paths = [
            os.path.expanduser('~/.local/share/icons/cp-tool.png'),
            os.path.join(os.path.dirname(__file__), 'cp-tool-icon.png'),
            '/usr/share/icons/hicolor/512x512/apps/cp-tool.png'
        ]
        for icon_path in icon_paths:
            if os.path.exists(icon_path):
                self.setWindowIcon(QIcon(icon_path))
                break
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        
        # Left side - Serial Monitor
        left_panel = self.create_serial_panel()
        main_layout.addWidget(left_panel, 3)
        
        # Right side - Flash Tool
        right_panel = self.create_flash_panel()
        main_layout.addWidget(right_panel, 2)
    
    def create_serial_panel(self):
        """Create the serial monitor panel"""
        group = QGroupBox("Serial Monitor")
        layout = QVBoxLayout()
        
        # Connection controls
        connection_layout = QHBoxLayout()
        
        # Port selector
        self.port_combo = QComboBox()
        self.refresh_ports()
        connection_layout.addWidget(QLabel("Port:"))
        connection_layout.addWidget(self.port_combo)
        
        # Baud rate selector
        self.baud_combo = QComboBox()
        self.baud_combo.addItems(['9600', '115200', '230400', '460800', '921600'])
        self.baud_combo.setCurrentText('115200')
        connection_layout.addWidget(QLabel("Baud:"))
        connection_layout.addWidget(self.baud_combo)
        
        # Refresh button
        self.refresh_btn = QPushButton("🔄 Refresh")
        self.refresh_btn.clicked.connect(self.refresh_ports)
        connection_layout.addWidget(self.refresh_btn)
        
        # Connect button
        self.connect_btn = QPushButton("Connect")
        self.connect_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.connect_btn.clicked.connect(self.toggle_connection)
        connection_layout.addWidget(self.connect_btn)
        
        layout.addLayout(connection_layout)

        # Device info display
        info_layout = QHBoxLayout()
        info_layout.addWidget(QLabel("Firmware:"))
        self.firmware_label = QLabel("Unknown")
        self.firmware_label.setStyleSheet("color: #ffaa00; font-weight: bold;")
        info_layout.addWidget(self.firmware_label)

        info_layout.addWidget(QLabel("S/N:"))
        self.sn_label = QLabel("Unknown")
        self.sn_label.setStyleSheet("color: #ffaa00; font-weight: bold;")
        info_layout.addWidget(self.sn_label)
        info_layout.addStretch()
        layout.addLayout(info_layout)

        # Output display
        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setStyleSheet("""
            QTextEdit {
                background-color: #1e1e1e;
                color: #00ff00;
                font-family: 'Courier New', monospace;
                font-size: 10pt;
            }
        """)
        layout.addWidget(self.output_text)
        
        # Input controls
        input_layout = QHBoxLayout()
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Type command and press Enter...")
        self.input_field.returnPressed.connect(self.send_command)
        self.input_field.setEnabled(False)
        input_layout.addWidget(self.input_field)

        self.send_btn = QPushButton("Send")
        self.send_btn.clicked.connect(self.send_command)
        self.send_btn.setEnabled(False)
        input_layout.addWidget(self.send_btn)

        self.clear_btn = QPushButton("Clear")
        self.clear_btn.clicked.connect(self.clear_output)
        input_layout.addWidget(self.clear_btn)

        # Font size controls
        font_layout = QHBoxLayout()
        font_layout.addWidget(QLabel("Font Size:"))
        self.font_size_combo = QComboBox()
        self.font_size_combo.addItems(['8', '9', '10', '11', '12', '14', '16', '18'])
        self.font_size_combo.setCurrentText('10')
        self.font_size_combo.currentTextChanged.connect(self.change_font_size)
        font_layout.addWidget(self.font_size_combo)

        self.popup_btn = QPushButton("⤢ Pop Out")
        self.popup_btn.clicked.connect(self.popup_terminal)
        font_layout.addWidget(self.popup_btn)

        self.autoscroll_checkbox = QCheckBox("Auto-scroll")
        self.autoscroll_checkbox.setChecked(True)
        self.autoscroll_checkbox.stateChanged.connect(self.toggle_autoscroll)
        font_layout.addWidget(self.autoscroll_checkbox)

        font_layout.addStretch()
        input_layout.addLayout(font_layout)
        
        layout.addLayout(input_layout)
        
        group.setLayout(layout)
        return group
    
    def create_flash_panel(self):
        """Create the ESP32 flash tool panel"""
        group = QGroupBox("ESP32 Flash Tool")
        layout = QVBoxLayout()
        
        # File selectors
        self.bootloader_selector = self.create_file_selector(
            "Bootloader (0x1000):",
            lambda: self.select_file('bootloader')
        )
        layout.addWidget(self.bootloader_selector)

        self.partition_selector = self.create_file_selector(
            "Partition Table (0x8000):",
            lambda: self.select_file('partition')
        )
        layout.addWidget(self.partition_selector)

        self.ota_selector = self.create_file_selector(
            "OTA Data (0xe000):",
            lambda: self.select_file('ota')
        )
        layout.addWidget(self.ota_selector)

        self.firmware_selector = self.create_file_selector(
            "Firmware (0x10000):",
            lambda: self.select_file('firmware')
        )
        layout.addWidget(self.firmware_selector)
        
        # Flash button
        self.flash_btn = QPushButton("⚡ Flash ESP32")
        self.flash_btn.setStyleSheet("""
            QPushButton {
                background-color: #ff9800;
                color: white;
                font-weight: bold;
                font-size: 14pt;
                padding: 10px;
            }
            QPushButton:hover {
                background-color: #f57c00;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
        """)
        self.flash_btn.clicked.connect(self.flash_esp32)
        layout.addWidget(self.flash_btn)
        
        # Info text
        info_label = QLabel(
            "⚠️ Make sure esptool is installed:\n"
            "pip install esptool\n\n"
            "Select all 4 binary files, then click Flash."
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("background-color: #fff3cd; padding: 10px; border-radius: 5px;")
        layout.addWidget(info_label)
        
        layout.addStretch()
        
        group.setLayout(layout)
        return group
    
    def create_file_selector(self, label_text, callback):
        """Create a file selector widget"""
        container = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 5, 0, 5)
        
        label = QLabel(label_text)
        label.setStyleSheet("font-weight: bold;")
        layout.addWidget(label)
        
        btn = QPushButton("📁 Select File")
        btn.clicked.connect(callback)
        layout.addWidget(btn)
        
        file_label = QLabel("No file selected")
        file_label.setStyleSheet("color: #666; font-size: 9pt;")
        file_label.setWordWrap(True)
        layout.addWidget(file_label)
        
        container.setLayout(layout)
        container.file_label = file_label  # Store reference for later updates
        return container
    
    def refresh_ports(self):
        """Refresh the list of available serial ports"""
        self.port_combo.clear()
        ports = serial.tools.list_ports.comports()
        for port in ports:
            self.port_combo.addItem(f"{port.device} - {port.description}", port.device)
        
        if self.port_combo.count() == 0:
            self.port_combo.addItem("No ports found")
    
    def toggle_connection(self):
        """Connect or disconnect from serial port"""
        if self.serial_port is None or not self.serial_port.is_open:
            self.connect_serial()
        else:
            self.disconnect_serial()
    
    def connect_serial(self):
        """Connect to the selected serial port"""
        if self.port_combo.count() == 0 or self.port_combo.currentText() == "No ports found":
            self.append_output("Error: No serial ports available\n")
            return
        
        port = self.port_combo.currentData()
        baud = int(self.baud_combo.currentText())
        
        try:
            self.serial_port = serial.Serial(port, baud, timeout=1)
            self.append_output(f"✓ Connected to {port} at {baud} baud\n")
            
            # Start reader thread
            self.reader_thread = SerialReaderThread(self.serial_port)
            self.reader_thread.data_received.connect(self.append_output)
            self.reader_thread.start()
            
            # Update UI
            self.connect_btn.setText("Disconnect")
            self.connect_btn.setStyleSheet("background-color: #f44336; color: white; font-weight: bold;")
            self.input_field.setEnabled(True)
            self.send_btn.setEnabled(True)
            self.port_combo.setEnabled(False)
            self.baud_combo.setEnabled(False)
            
        except serial.SerialException as e:
            if "Permission denied" in str(e):
                error_msg = (
                    f"Permission denied: {port}\n\n"
                    "To fix this, run:\n"
                    f"sudo usermod -a -G dialout $USER\n\n"
                    "Then log out and log back in.\n\n"
                    "Or for a temporary fix:\n"
                    f"sudo chmod 666 {port}"
                )
                self.append_output(f"Error: {error_msg}\n")
                QMessageBox.critical(self, "Permission Denied", error_msg)
            else:
                self.append_output(f"Error: {str(e)}\n")
                QMessageBox.critical(self, "Connection Error", str(e))
        except Exception as e:
            self.append_output(f"Error: {str(e)}\n")
            QMessageBox.critical(self, "Connection Error", str(e))
    
    def disconnect_serial(self):
        """Disconnect from serial port"""
        try:
            # Stop reader thread first
            if self.reader_thread:
                if self.reader_thread.isRunning():
                    self.reader_thread.stop()
                    self.reader_thread.wait(2000)  # Wait up to 2 seconds
                    if self.reader_thread.isRunning():
                        self.reader_thread.terminate()
                        self.reader_thread.wait()

            # Close serial port
            if self.serial_port:
                try:
                    if self.serial_port.is_open:
                        self.serial_port.close()
                except:
                    pass

            # Clear references
            self.serial_port = None
            self.reader_thread = None

        except Exception as e:
            print(f"Disconnect error: {str(e)}")
        finally:
            # Always update UI regardless of errors
            self.output_text.moveCursor(QTextCursor.End)
            self.output_text.insertPlainText("✗ Disconnected\n")
            self.output_text.moveCursor(QTextCursor.End)

            # Reset device info
            self.firmware_version = "Unknown"
            self.serial_number = "Unknown"
            self.firmware_label.setText("Unknown")
            self.sn_label.setText("Unknown")

            # Update UI
            self.connect_btn.setText("Connect")
            self.connect_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
            self.input_field.setEnabled(False)
            self.send_btn.setEnabled(False)
            self.port_combo.setEnabled(True)
            self.baud_combo.setEnabled(True)
    
    def send_command(self):
        """Send command to serial port"""
        if self.serial_port and self.serial_port.is_open:
            command = self.input_field.text()
            if command:
                try:
                    self.serial_port.write((command + '\n').encode('utf-8'))
                    self.input_field.clear()
                except Exception as e:
                    self.append_output(f"Send error: {str(e)}\n")
    
    def append_output(self, text):
        """Append text to output display"""
        self.output_text.moveCursor(QTextCursor.End)
        self.output_text.insertPlainText(text)

        # Auto-scroll if enabled
        if self.autoscroll_enabled:
            self.output_text.moveCursor(QTextCursor.End)

        # Parse for firmware version and serial number
        self.parse_device_info(text)

        # Update popup window if open
        if self.popup_window and self.popup_window.isVisible():
            self.popup_window.text_edit.moveCursor(QTextCursor.End)
            self.popup_window.text_edit.insertPlainText(text)
            if self.popup_window.autoscroll_enabled:
                self.popup_window.text_edit.moveCursor(QTextCursor.End)

    def parse_device_info(self, text):
        """Extract firmware version and serial number from output"""
        # Look for firmware version pattern: "App version:      X.X.X"
        version_match = re.search(r'App version:\s+(\S+)', text)
        if version_match:
            self.firmware_version = version_match.group(1)
            self.firmware_label.setText(self.firmware_version)

        # Look for Wifi SoftAP MAC (Serial Number)
        sn_match = re.search(r'Wifi SoftAP MAC:\s+([\dA-F:]+)', text)
        if sn_match:
            self.serial_number = sn_match.group(1)
            self.sn_label.setText(self.serial_number)
    
    def clear_output(self):
        """Clear the output display"""
        self.output_text.clear()

    def change_font_size(self, size):
        """Change the font size of the output display"""
        self.output_text.setStyleSheet(f"""
            QTextEdit {{
                background-color: #1e1e1e;
                color: #00ff00;
                font-family: 'Courier New', monospace;
                font-size: {size}pt;
            }}
        """)

    def toggle_autoscroll(self, state):
        """Toggle auto-scroll on/off"""
        self.autoscroll_enabled = (state == 2)  # Qt.Checked == 2

    def popup_terminal(self):
        """Open terminal output in a separate window"""
        if self.popup_window is None or not self.popup_window.isVisible():
            self.popup_window = TerminalPopup(self)
            self.popup_window.show()
        else:
            # If already open, bring it to front and update content
            self.popup_window.raise_()
            self.popup_window.activateWindow()
            self.popup_window.update_content()
    
    def select_file(self, file_type):
        """Open file dialog to select a binary file"""
        filename, _ = QFileDialog.getOpenFileName(
            self, 
            f"Select {file_type} file",
            "",
            "Binary Files (*.bin);;All Files (*)"
        )
        
        if filename:
            # Store the file path
            if file_type == 'bootloader':
                self.bootloader_file = filename
                self.bootloader_selector.file_label.setText(f"✓ {os.path.basename(filename)}")
                self.bootloader_selector.file_label.setStyleSheet("color: green; font-size: 9pt;")
            elif file_type == 'partition':
                self.partition_file = filename
                self.partition_selector.file_label.setText(f"✓ {os.path.basename(filename)}")
                self.partition_selector.file_label.setStyleSheet("color: green; font-size: 9pt;")
            elif file_type == 'ota':
                self.ota_file = filename
                self.ota_selector.file_label.setText(f"✓ {os.path.basename(filename)}")
                self.ota_selector.file_label.setStyleSheet("color: green; font-size: 9pt;")
            elif file_type == 'firmware':
                self.firmware_file = filename
                self.firmware_selector.file_label.setText(f"✓ {os.path.basename(filename)}")
                self.firmware_selector.file_label.setStyleSheet("color: green; font-size: 9pt;")
    
    def flash_esp32(self):
        """Flash the ESP32 with selected files"""
        # Check if all files are selected
        if not all([self.bootloader_file, self.partition_file, self.ota_file, self.firmware_file]):
            QMessageBox.warning(self, "Missing Files", "Please select all 4 binary files before flashing.")
            return
        
        # Get the serial port
        if self.port_combo.count() == 0:
            QMessageBox.warning(self, "No Port", "No serial port selected.")
            return
        
        port = self.port_combo.currentData()
        
        # Disconnect if connected
        if self.serial_port and self.serial_port.is_open:
            self.disconnect_serial()
        
        # Build esptool command
        cmd = [
            'esptool.py',
            '--chip', 'esp32',
            '--port', port,
            '--baud', '460800',
            '--before', 'default_reset',
            '--after', 'hard_reset',
            'write_flash', '-z',
            '--flash_mode', 'dio',
            '--flash_freq', '40m',
            '--flash_size', 'detect',
            '0x1000', self.bootloader_file,
            '0x8000', self.partition_file,
            '0xe000', self.ota_file,
            '0x10000', self.firmware_file
        ]
        
        self.append_output("\n" + "="*50 + "\n")
        self.append_output("Starting ESP32 Flash Process...\n")
        self.append_output("="*50 + "\n")
        
        try:
            # Run esptool
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True
            )
            
            # Stream output
            for line in process.stdout:
                self.append_output(line)
                QApplication.processEvents()  # Keep GUI responsive
            
            process.wait()
            
            if process.returncode == 0:
                self.append_output("\n✓ Flash completed successfully!\n")
                QMessageBox.information(self, "Success", "ESP32 flashed successfully!")
            else:
                self.append_output(f"\n✗ Flash failed with code {process.returncode}\n")
                QMessageBox.warning(self, "Flash Failed", "Flash process failed. Check output for details.")
        
        except FileNotFoundError:
            error_msg = "esptool.py not found. Please install it:\npip install esptool"
            self.append_output(f"\n✗ Error: {error_msg}\n")
            QMessageBox.critical(self, "esptool Not Found", error_msg)
        except Exception as e:
            self.append_output(f"\n✗ Error: {str(e)}\n")
            QMessageBox.critical(self, "Flash Error", str(e))
    
    def closeEvent(self, event):
        """Handle window close event"""
        event.accept()

        try:
            # Close popup window immediately
            if self.popup_window:
                self.popup_window.close()
                self.popup_window.deleteLater()
                self.popup_window = None

            # Force stop reader thread
            if self.reader_thread:
                self.reader_thread.running = False
                if self.reader_thread.isRunning():
                    self.reader_thread.terminate()
                    self.reader_thread.wait(50)

            # Close serial port
            if self.serial_port and self.serial_port.is_open:
                try:
                    self.serial_port.close()
                except:
                    pass
                self.serial_port = None

        except Exception as e:
            print(f"Error during cleanup: {e}")

        # Force quit
        QApplication.instance().quit()
        import sys
        sys.exit(0)


def main():
    # Set WM_CLASS BEFORE creating QApplication
    import os
    os.environ['RESOURCE_NAME'] = 'cp-tool'

    # Modify sys.argv[0] to set proper WM_CLASS
    import sys
    original_argv0 = sys.argv[0]
    sys.argv[0] = 'cp-tool'

    app = QApplication(sys.argv)

    # Restore original argv[0]
    sys.argv[0] = original_argv0

    # Set application metadata for proper window grouping
    app.setApplicationName("cp-tool")
    app.setApplicationDisplayName("CP Tool")
    app.setDesktopFileName("cp-tool.desktop")

    # Ensure app quits when last window closes
    app.setQuitOnLastWindowClosed(True)

    window = ESP32FlasherApp()
    window.show()

    # Run the application
    exit_code = app.exec_()

    # Clean exit
    sys.exit(exit_code)


if __name__ == '__main__':
    main()