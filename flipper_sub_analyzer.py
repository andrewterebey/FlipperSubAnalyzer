#!/usr/bin/env python3
"""
Flipper Zero .sub File Analyzer
===============================

A comprehensive GUI tool for analyzing Flipper Zero Sub-GHz signal captures.
Designed for RF signal processing and radar cross section analysis applications.

Author: Created for Boeing RCS Engineering Application
Dependencies: tkinter, matplotlib, numpy
Usage: python flipper_sub_analyzer.py
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import tkinterdnd2 as tkdnd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import numpy as np
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import threading


class SubFileParser:
    """Parser for Flipper Zero .sub files."""
    
    def __init__(self):
        self.supported_protocols = {
            'AM650', 'AM270', 'FM238', 'FM476', 'Princeton', 'Nice_FLO', 
            'Came', 'Linear', 'Gate_TX', 'DoorHan', 'Holtek', 'Somfy_Telis',
            'Star_Line', 'Nero_Sketch', 'Ido', 'Faac_SLH', 'Nero_Radio',
            'Chamberlain_Code', 'Power_Smart', 'Magellan', 'Intertechno_V3',
            'Doitrand', 'Ansonic', 'SMC5326', 'Holtek_HT12X'
        }
    
    def parse_file(self, file_path: str) -> Dict:
        """
        Parse a Flipper Zero .sub file and extract all relevant data.
        
        Args:
            file_path: Path to the .sub file
            
        Returns:
            Dictionary containing parsed data and metadata
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Initialize result structure
            result = {
                'file_path': file_path,
                'file_name': Path(file_path).name,
                'parsing_timestamp': datetime.now().isoformat(),
                'version': self._extract_field(content, 'Version'),
                'frequency': self._extract_frequency(content),
                'preset': self._extract_field(content, 'Preset'),
                'protocol': self._extract_field(content, 'Protocol'),
                'modulation': self._extract_modulation(content),
                'bit_count': self._extract_bit_count(content),
                'key': self._extract_field(content, 'Key'),
                'te': self._extract_field(content, 'TE'),
                'repeat': self._extract_field(content, 'Repeat'),
                'raw_data': self._extract_raw_data(content),
                'pulse_durations': [],
                'total_samples': 0,
                'parsing_success': True,
                'error_message': None
            }
            
            # Process raw data into pulse durations
            if result['raw_data']:
                result['pulse_durations'] = self._process_raw_data(result['raw_data'])
                result['total_samples'] = len(result['pulse_durations'])
            
            return result
            
        except Exception as e:
            return {
                'file_path': file_path,
                'file_name': Path(file_path).name,
                'parsing_timestamp': datetime.now().isoformat(),
                'parsing_success': False,
                'error_message': str(e),
                'frequency': None,
                'protocol': None,
                'pulse_durations': [],
                'total_samples': 0
            }
    
    def _extract_field(self, content: str, field_name: str) -> Optional[str]:
        """Extract a field value from the .sub file content."""
        pattern = rf'^{field_name}:\s*(.+)$'
        match = re.search(pattern, content, re.MULTILINE | re.IGNORECASE)
        return match.group(1).strip() if match else None
    
    def _extract_frequency(self, content: str) -> Optional[int]:
        """Extract and convert frequency to Hz."""
        freq_str = self._extract_field(content, 'Frequency')
        if freq_str:
            try:
                return int(freq_str)
            except ValueError:
                return None
        return None
    
    def _extract_modulation(self, content: str) -> Optional[str]:
        """Extract modulation type, inferring from protocol if not explicit."""
        # First try direct modulation field
        modulation = self._extract_field(content, 'Modulation')
        if modulation:
            return modulation
        
        # Infer from protocol name
        protocol = self._extract_field(content, 'Protocol')
        if protocol:
            if 'AM' in protocol.upper():
                return 'ASK'
            elif 'FM' in protocol.upper():
                return 'FSK'
            elif any(p in protocol for p in ['Princeton', 'Came', 'Nice']):
                return 'ASK'
        
        return 'Unknown'
    
    def _extract_bit_count(self, content: str) -> Optional[int]:
        """Extract bit count from the file."""
        bit_str = self._extract_field(content, 'Bit')
        if bit_str:
            try:
                return int(bit_str)
            except ValueError:
                return None
        return None
    
    def _extract_raw_data(self, content: str) -> List[str]:
        """Extract RAW_Data lines from the file."""
        raw_lines = []
        lines = content.split('\n')
        
        for line in lines:
            line = line.strip()
            if line.startswith('RAW_Data:'):
                # Remove 'RAW_Data:' prefix and extract the data
                raw_data = line[9:].strip()
                if raw_data:
                    raw_lines.append(raw_data)
        
        return raw_lines
    
    def _process_raw_data(self, raw_lines: List[str]) -> List[int]:
        """Process raw data lines into pulse duration arrays."""
        all_durations = []
        
        for line in raw_lines:
            # Split by whitespace and convert to integers
            durations = []
            for duration_str in line.split():
                try:
                    # Handle negative values (which indicate signal polarity)
                    duration = abs(int(duration_str))
                    durations.append(duration)
                except ValueError:
                    continue
            all_durations.extend(durations)
        
        return all_durations


class SignalAnalyzer:
    """Analyzer for RF signal characteristics from pulse data."""
    
    def analyze_pulses(self, pulse_durations: List[int]) -> Dict:
        """
        Analyze pulse duration data to extract signal characteristics.
        
        Args:
            pulse_durations: List of pulse durations in microseconds
            
        Returns:
            Dictionary containing analysis results
        """
        if not pulse_durations:
            return {
                'total_duration_us': 0,
                'total_duration_ms': 0,
                'num_pulses': 0,
                'analysis_error': 'No pulse data available'
            }
        
        pulse_array = np.array(pulse_durations)
        
        # Basic timing analysis
        total_duration_us = np.sum(pulse_array)
        total_duration_ms = total_duration_us / 1000.0
        num_pulses = len(pulse_durations)
        
        # Statistical analysis
        mean_duration = np.mean(pulse_array)
        median_duration = np.median(pulse_array)
        std_duration = np.std(pulse_array)
        min_duration = np.min(pulse_array)
        max_duration = np.max(pulse_array)
        
        # Duty cycle estimation (assuming alternating high/low)
        high_pulses = pulse_array[::2] if len(pulse_array) > 1 else pulse_array
        low_pulses = pulse_array[1::2] if len(pulse_array) > 1 else []
        
        high_time = np.sum(high_pulses)
        low_time = np.sum(low_pulses) if len(low_pulses) > 0 else 0
        duty_cycle = high_time / total_duration_us if total_duration_us > 0 else 0
        
        # Pattern analysis
        bit_rate_estimate = self._estimate_bit_rate(pulse_array)
        dominant_patterns = self._find_dominant_patterns(pulse_durations)
        
        # Timing regularity
        timing_regularity = 1.0 / (1.0 + std_duration / mean_duration) if mean_duration > 0 else 0
        
        return {
            'total_duration_us': int(total_duration_us),
            'total_duration_ms': float(total_duration_ms),
            'num_pulses': num_pulses,
            'mean_pulse_duration_us': float(mean_duration),
            'median_pulse_duration_us': float(median_duration),
            'std_pulse_duration_us': float(std_duration),
            'min_pulse_duration_us': int(min_duration),
            'max_pulse_duration_us': int(max_duration),
            'duty_cycle_estimate': float(duty_cycle),
            'high_pulse_count': len(high_pulses),
            'low_pulse_count': len(low_pulses),
            'avg_high_duration_us': float(np.mean(high_pulses)) if len(high_pulses) > 0 else 0,
            'avg_low_duration_us': float(np.mean(low_pulses)) if len(low_pulses) > 0 else 0,
            'estimated_bit_rate_bps': bit_rate_estimate,
            'timing_regularity': float(timing_regularity),
            'dominant_patterns': dominant_patterns,
            'unique_durations': len(np.unique(pulse_array))
        }
    
    def _estimate_bit_rate(self, pulse_array: np.ndarray) -> Optional[float]:
        """Estimate bit rate from pulse patterns."""
        if len(pulse_array) < 4:
            return None
        
        # Look for repeating short patterns that might represent bits
        short_pulses = pulse_array[pulse_array < np.percentile(pulse_array, 75)]
        if len(short_pulses) < 2:
            return None
        
        # Estimate bit period as 2x median short pulse (assuming Manchester or similar)
        median_short = np.median(short_pulses)
        bit_period_us = 2 * median_short
        
        if bit_period_us > 0:
            return 1e6 / bit_period_us  # Convert to bits per second
        
        return None
    
    def _find_dominant_patterns(self, pulse_durations: List[int], max_patterns: int = 5) -> List[Dict]:
        """Find the most common pulse duration patterns."""
        from collections import Counter
        
        # Count occurrences of each duration
        duration_counts = Counter(pulse_durations)
        
        # Get most common patterns
        most_common = duration_counts.most_common(max_patterns)
        
        patterns = []
        total_pulses = len(pulse_durations)
        
        for duration, count in most_common:
            patterns.append({
                'duration_us': duration,
                'count': count,
                'percentage': (count / total_pulses) * 100 if total_pulses > 0 else 0
            })
        
        return patterns
    
    def create_waveform(self, pulse_durations: List[int], sample_rate_mhz: float = 1.0) -> Tuple[np.ndarray, np.ndarray]:
        """
        Convert pulse durations into a digital waveform for visualization.
        
        Args:
            pulse_durations: List of pulse durations in microseconds
            sample_rate_mhz: Sampling rate in MHz for waveform generation
            
        Returns:
            Tuple of (time_array, amplitude_array)
        """
        if not pulse_durations:
            return np.array([]), np.array([])
        
        # Calculate total time and create time base
        total_time_us = sum(pulse_durations)
        samples_per_us = sample_rate_mhz
        total_samples = int(total_time_us * samples_per_us)
        
        time_us = np.linspace(0, total_time_us, total_samples)
        amplitude = np.zeros(total_samples)
        
        # Generate alternating high/low waveform
        current_time = 0
        current_sample = 0
        
        for i, duration in enumerate(pulse_durations):
            # Determine amplitude (alternate between high and low)
            level = 1.0 if i % 2 == 0 else -1.0
            
            # Calculate sample range for this pulse
            end_time = current_time + duration
            end_sample = min(int(end_time * samples_per_us), total_samples)
            
            # Set amplitude for this pulse duration
            amplitude[current_sample:end_sample] = level
            
            current_time = end_time
            current_sample = end_sample
            
            if current_sample >= total_samples:
                break
        
        return time_us, amplitude


class FlipperSubAnalyzerGUI:
    """Main GUI application for Flipper Zero .sub file analysis."""
    
    def __init__(self):
        # Initialize main window
        self.root = tkdnd.TkinterDnD.Tk()
        self.root.title("Flipper Zero .sub File Analyzer - Boeing RCS Engineering")
        self.root.geometry("1400x900")
        self.root.minsize(1200, 700)
        
        # Initialize components
        self.parser = SubFileParser()
        self.analyzer = SignalAnalyzer()
        
        # Data storage
        self.current_data = None
        self.analysis_results = None
        
        # Status
        self.status_var = tk.StringVar(value="Ready - Drop .sub files here or click 'Open File'")
        
        # Setup GUI
        self.setup_gui()
        self.setup_drag_drop()
    
    def setup_gui(self):
        """Setup the main GUI layout."""
        # Configure grid weights
        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)
        
        # Create main frames
        self.create_toolbar()
        self.create_main_content()
        self.create_status_bar()
    
    def create_toolbar(self):
        """Create the toolbar with file operations and export options."""
        toolbar = ttk.Frame(self.root)
        toolbar.grid(row=0, column=0, sticky='ew', padx=5, pady=5)
        
        # File operations
        ttk.Button(toolbar, text="Open File", command=self.open_file).pack(side='left', padx=(0, 5))
        ttk.Button(toolbar, text="Clear", command=self.clear_analysis).pack(side='left', padx=(0, 10))
        
        # Export operations
        export_frame = ttk.LabelFrame(toolbar, text="Export")
        export_frame.pack(side='left', padx=(10, 0), pady=2)
        
        ttk.Button(export_frame, text="Save PNG", command=self.export_png).pack(side='left', padx=2)
        ttk.Button(export_frame, text="Save JSON", command=self.export_json).pack(side='left', padx=2)
        
        # Info label
        info_label = ttk.Label(toolbar, text="Drag & Drop .sub files anywhere in the window")
        info_label.pack(side='right', padx=10)
    
    def create_main_content(self):
        """Create the main content area with panels."""
        # Main container
        main_frame = ttk.Frame(self.root)
        main_frame.grid(row=1, column=0, sticky='nsew', padx=5, pady=(0, 5))
        main_frame.grid_rowconfigure(0, weight=1)
        main_frame.grid_columnconfigure(1, weight=2)
        
        # Left panel for file info and metrics
        self.create_info_panel(main_frame)
        
        # Right panel for plots
        self.create_plot_panel(main_frame)
    
    def create_info_panel(self, parent):
        """Create the left panel with file information and metrics."""
        info_frame = ttk.Frame(parent)
        info_frame.grid(row=0, column=0, sticky='nsew', padx=(0, 5))
        info_frame.grid_rowconfigure(1, weight=1)
        
        # File information
        file_info_frame = ttk.LabelFrame(info_frame, text="File Information")
        file_info_frame.grid(row=0, column=0, sticky='ew', pady=(0, 5))
        file_info_frame.grid_columnconfigure(1, weight=1)
        
        # Create info labels
        self.info_labels = {}
        info_fields = [
            ('File Name', 'file_name'),
            ('Frequency', 'frequency'),
            ('Protocol', 'protocol'),
            ('Modulation', 'modulation'),
            ('Preset', 'preset'),
            ('Key', 'key')
        ]
        
        for i, (label, field) in enumerate(info_fields):
            ttk.Label(file_info_frame, text=f"{label}:").grid(row=i, column=0, sticky='w', padx=5, pady=2)
            self.info_labels[field] = ttk.Label(file_info_frame, text="N/A", foreground='blue')
            self.info_labels[field].grid(row=i, column=1, sticky='ew', padx=5, pady=2)
        
        # Analysis metrics
        metrics_frame = ttk.LabelFrame(info_frame, text="Signal Analysis")
        metrics_frame.grid(row=1, column=0, sticky='nsew', pady=(5, 0))
        
        # Scrollable text widget for metrics
        self.metrics_text = scrolledtext.ScrolledText(
            metrics_frame, 
            height=20, 
            width=40, 
            font=('Consolas', 9),
            wrap=tk.WORD
        )
        self.metrics_text.pack(fill='both', expand=True, padx=5, pady=5)
    
    def create_plot_panel(self, parent):
        """Create the right panel with matplotlib plots."""
        plot_frame = ttk.Frame(parent)
        plot_frame.grid(row=0, column=1, sticky='nsew')
        plot_frame.grid_rowconfigure(0, weight=1)
        plot_frame.grid_columnconfigure(0, weight=1)
        
        # Create matplotlib figure
        self.fig = Figure(figsize=(10, 8), dpi=100)
        self.fig.patch.set_facecolor('white')
        
        # Create subplots
        self.ax_waveform = self.fig.add_subplot(3, 1, 1)
        self.ax_histogram = self.fig.add_subplot(3, 1, 2)
        self.ax_pattern = self.fig.add_subplot(3, 1, 3)
        
        # Configure subplots
        self.ax_waveform.set_title('Digital Waveform - Reconstructed RF Signal Timeline')
        self.ax_waveform.set_xlabel('Time (ms)')
        self.ax_waveform.set_ylabel('Digital Logic Level (High/Low)')
        self.ax_waveform.grid(True, alpha=0.3)
        
        self.ax_histogram.set_title('Pulse Duration Distribution - RF Timing Analysis')
        self.ax_histogram.set_xlabel('Pulse Duration (μs)')
        self.ax_histogram.set_ylabel('Frequency Count')
        self.ax_histogram.grid(True, alpha=0.3)
        
        self.ax_pattern.set_title('Dominant Pulse Patterns - Most Common RF Timings')
        self.ax_pattern.set_xlabel('Pattern Rank (Most to Least Common)')
        self.ax_pattern.set_ylabel('Pulse Duration (μs)')
        self.ax_pattern.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        # Embed in tkinter
        self.canvas = FigureCanvasTkAgg(self.fig, plot_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky='nsew')
        
        # Add toolbar
        toolbar_frame = ttk.Frame(plot_frame)
        toolbar_frame.grid(row=1, column=0, sticky='ew')
        
        # Navigation toolbar would go here if needed
        # For now, just add a refresh button
        ttk.Button(toolbar_frame, text="Refresh Plots", command=self.refresh_plots).pack(side='left', padx=5, pady=5)
    
    def create_status_bar(self):
        """Create the status bar."""
        status_frame = ttk.Frame(self.root)
        status_frame.grid(row=2, column=0, sticky='ew', padx=5, pady=(0, 5))
        
        self.status_label = ttk.Label(status_frame, textvariable=self.status_var, relief='sunken')
        self.status_label.pack(fill='x')
    
    def setup_drag_drop(self):
        """Setup drag and drop functionality."""
        # Make the entire window accept drops
        self.root.drop_target_register(tkdnd.DND_FILES)
        self.root.dnd_bind('<<Drop>>', self.on_drop)
        
        # Also make specific widgets accept drops
        self.canvas.get_tk_widget().drop_target_register(tkdnd.DND_FILES)
        self.canvas.get_tk_widget().dnd_bind('<<Drop>>', self.on_drop)
    
    def on_drop(self, event):
        """Handle dropped files."""
        files = event.data.split()
        if files:
            # Take the first .sub file found
            for file_path in files:
                file_path = file_path.strip('{}')  # Remove braces if present
                if file_path.lower().endswith('.sub'):
                    self.load_file(file_path)
                    break
            else:
                messagebox.showwarning("Invalid File", "Please drop a .sub file")
    
    def open_file(self):
        """Open file dialog to select .sub file."""
        file_path = filedialog.askopenfilename(
            title="Select Flipper Zero .sub file",
            filetypes=[("Sub files", "*.sub"), ("All files", "*.*")]
        )
        
        if file_path:
            self.load_file(file_path)
    
    def load_file(self, file_path: str):
        """Load and analyze a .sub file."""
        self.status_var.set(f"Loading {Path(file_path).name}...")
        self.root.update()
        
        # Parse file in background thread to prevent GUI freezing
        def parse_and_analyze():
            try:
                # Parse the file
                self.current_data = self.parser.parse_file(file_path)
                
                if not self.current_data['parsing_success']:
                    self.root.after(0, lambda: messagebox.showerror(
                        "Parsing Error", 
                        f"Failed to parse file: {self.current_data.get('error_message', 'Unknown error')}"
                    ))
                    self.root.after(0, lambda: self.status_var.set("Error loading file"))
                    return
                
                # Analyze the signal
                self.analysis_results = self.analyzer.analyze_pulses(
                    self.current_data['pulse_durations']
                )
                
                # Update GUI in main thread
                self.root.after(0, self.update_display)
                self.root.after(0, lambda: self.status_var.set(f"Loaded: {Path(file_path).name}"))
                
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Error", f"Error processing file: {str(e)}"))
                self.root.after(0, lambda: self.status_var.set("Error processing file"))
        
        # Start parsing in background
        thread = threading.Thread(target=parse_and_analyze)
        thread.daemon = True
        thread.start()
    
    def update_display(self):
        """Update all GUI elements with the loaded data."""
        if not self.current_data or not self.analysis_results:
            return
        
        # Update file information
        self.update_file_info()
        
        # Update metrics display
        self.update_metrics_display()
        
        # Update plots
        self.update_plots()
    
    def update_file_info(self):
        """Update the file information panel."""
        data = self.current_data
        
        # Helper function to format values
        def format_value(value):
            if value is None:
                return "N/A"
            elif isinstance(value, int) and 'frequency' in str(value.__class__).lower():
                # Format frequency with units
                if data.get('frequency'):
                    freq_hz = data['frequency']
                    if freq_hz >= 1e9:
                        return f"{freq_hz/1e9:.3f} GHz"
                    elif freq_hz >= 1e6:
                        return f"{freq_hz/1e6:.3f} MHz"
                    elif freq_hz >= 1e3:
                        return f"{freq_hz/1e3:.3f} kHz"
                    else:
                        return f"{freq_hz} Hz"
                return "N/A"
            else:
                return str(value)
        
        # Update labels
        self.info_labels['file_name'].config(text=data.get('file_name', 'N/A'))
        
        # Format frequency specially
        if data.get('frequency'):
            freq_hz = data['frequency']
            if freq_hz >= 1e9:
                freq_str = f"{freq_hz/1e9:.3f} GHz"
            elif freq_hz >= 1e6:
                freq_str = f"{freq_hz/1e6:.3f} MHz"
            elif freq_hz >= 1e3:
                freq_str = f"{freq_hz/1e3:.3f} kHz"
            else:
                freq_str = f"{freq_hz} Hz"
        else:
            freq_str = "N/A"
        
        self.info_labels['frequency'].config(text=freq_str)
        self.info_labels['protocol'].config(text=data.get('protocol', 'N/A'))
        self.info_labels['modulation'].config(text=data.get('modulation', 'N/A'))
        self.info_labels['preset'].config(text=data.get('preset', 'N/A'))
        self.info_labels['key'].config(text=data.get('key', 'N/A'))
    
    def update_metrics_display(self):
        """Update the metrics text display."""
        self.metrics_text.delete(1.0, tk.END)
        
        if not self.analysis_results:
            self.metrics_text.insert(tk.END, "No analysis results available")
            return
        
        results = self.analysis_results
        
        # Format the metrics with professional descriptions
        metrics_text = "🔬 RF SIGNAL TIMING ANALYSIS\n"
        metrics_text += "═" * 40 + "\n"
        metrics_text += f"Signal Duration: {results['total_duration_ms']:.2f} ms\n"
        metrics_text += f"Total Pulse Count: {results['num_pulses']} transitions\n"
        metrics_text += f"Average Pulse Width: {results['mean_pulse_duration_us']:.1f} μs\n"
        metrics_text += f"Timing Variation (σ): {results['std_pulse_duration_us']:.1f} μs\n"
        metrics_text += f"Pulse Range: {results['min_pulse_duration_us']}-{results['max_pulse_duration_us']} μs\n"
        metrics_text += f"Clock Stability: {results['timing_regularity']:.1%} (consistency)\n\n"
        
        metrics_text += "⚡ RF POWER & MODULATION\n"
        metrics_text += "═" * 40 + "\n"
        metrics_text += f"Duty Cycle: {results['duty_cycle_estimate']:.1%} (on-time ratio)\n"
        metrics_text += f"High State Pulses: {results['high_pulse_count']}\n"
        metrics_text += f"Low State Pulses: {results['low_pulse_count']}\n"
        metrics_text += f"Avg HIGH Duration: {results['avg_high_duration_us']:.1f} μs\n"
        metrics_text += f"Avg LOW Duration: {results['avg_low_duration_us']:.1f} μs\n"
        
        if results['estimated_bit_rate_bps']:
            metrics_text += f"Data Rate Estimate: {results['estimated_bit_rate_bps']:.0f} bps\n"
        
        metrics_text += f"Unique Timing States: {results['unique_durations']}\n\n"
        
        metrics_text += "📊 MOST COMMON RF PATTERNS\n"
        metrics_text += "═" * 40 + "\n"
        for i, pattern in enumerate(results['dominant_patterns']):
            metrics_text += f"#{i+1}: {pattern['duration_us']}μs pulse\n"
            metrics_text += f"    Appears {pattern['count']} times ({pattern['percentage']:.1f}%)\n"
        
        self.metrics_text.insert(tk.END, metrics_text)
    
    def update_plots(self):
        """Update all plots with current data."""
        if not self.current_data or not self.analysis_results:
            return
        
        # Clear existing plots
        self.ax_waveform.clear()
        self.ax_histogram.clear()
        self.ax_pattern.clear()
        
        pulse_durations = self.current_data['pulse_durations']
        
        if not pulse_durations:
            # Show empty plots with message
            self.ax_waveform.text(0.5, 0.5, 'No pulse data available', 
                                ha='center', va='center', transform=self.ax_waveform.transAxes)
            self.canvas.draw()
            return
        
        # Plot 1: Waveform
        try:
            time_us, amplitude = self.analyzer.create_waveform(pulse_durations, sample_rate_mhz=0.1)
            if len(time_us) > 0:
                # Convert to milliseconds for display
                time_ms = time_us / 1000.0
                
                # Limit display to first 100ms or all data if shorter
                max_time = min(100, time_ms[-1]) if len(time_ms) > 0 else 100
                mask = time_ms <= max_time
                
                self.ax_waveform.plot(time_ms[mask], amplitude[mask], 'b-', linewidth=1)
                self.ax_waveform.set_xlim(0, max_time)
                self.ax_waveform.set_ylim(-1.2, 1.2)
                self.ax_waveform.set_title(f'RF Signal Reconstruction - First {max_time:.0f}ms (Digital Logic View)')
                self.ax_waveform.set_xlabel('Time (ms)')
                self.ax_waveform.set_ylabel('Amplitude')
                self.ax_waveform.grid(True, alpha=0.3)
        except Exception as e:
            self.ax_waveform.text(0.5, 0.5, f'Waveform Error: {str(e)}', 
                                ha='center', va='center', transform=self.ax_waveform.transAxes)
        
        # Plot 2: Pulse Duration Histogram
        try:
            self.ax_histogram.hist(pulse_durations, bins=min(50, len(set(pulse_durations))), 
                                 alpha=0.7, color='green', edgecolor='black')
            self.ax_histogram.set_title('RF Pulse Timing Distribution - Signal Characterization')
            self.ax_histogram.set_xlabel('Duration (μs)')
            self.ax_histogram.set_ylabel('Count')
            self.ax_histogram.grid(True, alpha=0.3)
        except Exception as e:
            self.ax_histogram.text(0.5, 0.5, f'Histogram Error: {str(e)}', 
                                 ha='center', va='center', transform=self.ax_histogram.transAxes)
        
        # Plot 3: Dominant Patterns
        try:
            patterns = self.analysis_results['dominant_patterns']
            if patterns:
                durations = [p['duration_us'] for p in patterns[:10]]  # Top 10
                counts = [p['count'] for p in patterns[:10]]
                
                bars = self.ax_pattern.bar(range(len(durations)), durations, 
                                         alpha=0.7, color='orange')
                
                # Add count labels on bars
                for bar, count in zip(bars, counts):
                    height = bar.get_height()
                    self.ax_pattern.text(bar.get_x() + bar.get_width()/2., height,
                                       f'{count}', ha='center', va='bottom', fontsize=8)
                
                self.ax_pattern.set_title('Dominant RF Timing Patterns - Protocol Analysis')
                self.ax_pattern.set_xlabel('Pattern Rank')
                self.ax_pattern.set_ylabel('Duration (μs)')
                self.ax_pattern.set_xticks(range(len(durations)))
                self.ax_pattern.set_xticklabels([f'#{i+1}' for i in range(len(durations))])
                self.ax_pattern.grid(True, alpha=0.3)
        except Exception as e:
            self.ax_pattern.text(0.5, 0.5, f'Pattern Error: {str(e)}', 
                               ha='center', va='center', transform=self.ax_pattern.transAxes)
        
        # Adjust layout and redraw
        self.fig.tight_layout()
        self.canvas.draw()
    
    def refresh_plots(self):
        """Refresh the plots."""
        if self.current_data and self.analysis_results:
            self.update_plots()
    
    def clear_analysis(self):
        """Clear all analysis data and reset the interface."""
        self.current_data = None
        self.analysis_results = None
        
        # Clear info labels
        for label in self.info_labels.values():
            label.config(text="N/A")
        
        # Clear metrics
        self.metrics_text.delete(1.0, tk.END)
        self.metrics_text.insert(tk.END, "No file loaded")
        
        # Clear plots
        self.ax_waveform.clear()
        self.ax_histogram.clear()
        self.ax_pattern.clear()
        
        # Add empty state messages
        for ax in [self.ax_waveform, self.ax_histogram, self.ax_pattern]:
            ax.text(0.5, 0.5, 'No data - drop a .sub file to begin', 
                   ha='center', va='center', transform=ax.transAxes, 
                   fontsize=12, color='gray')
        
        self.canvas.draw()
        self.status_var.set("Ready - Drop .sub files here or click 'Open File'")
    
    def export_png(self):
        """Export the current plots as PNG."""
        if not self.current_data:
            messagebox.showwarning("No Data", "No analysis data available to export")
            return
        
        # Bring the main window to front first
        self.root.lift()
        self.root.attributes('-topmost', True)
        self.root.after_idle(self.root.attributes, '-topmost', False)
        
        file_path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save RF Analysis Plots as PNG",
            defaultextension=".png",
            filetypes=[("PNG files", "*.png"), ("All files", "*.*")],
            initialfile=f"{Path(self.current_data['file_name']).stem}_rf_analysis.png"
        )
        
        if file_path:
            try:
                # Ensure the plot is updated before saving
                self.canvas.draw()
                self.fig.savefig(file_path, dpi=300, bbox_inches='tight', facecolor='white')
                self.status_var.set(f"PNG saved: {Path(file_path).name}")
                messagebox.showinfo("Export Success", f"RF analysis plots saved to:\n{file_path}")
            except Exception as e:
                error_msg = f"Failed to save PNG: {str(e)}"
                self.status_var.set("Export failed")
                messagebox.showerror("Export Error", error_msg)
    
    def export_json(self):
        """Export the analysis results as JSON."""
        if not self.current_data or not self.analysis_results:
            messagebox.showwarning("No Data", "No analysis data available to export")
            return
        
        # Bring the main window to front first
        self.root.lift()
        self.root.attributes('-topmost', True)
        self.root.after_idle(self.root.attributes, '-topmost', False)
        
        file_path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save RF Analysis Report as JSON",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            initialfile=f"{Path(self.current_data['file_name']).stem}_rf_report.json"
        )
        
        if file_path:
            try:
                # Combine all data for export
                export_data = {
                    'export_info': {
                        'timestamp': datetime.now().isoformat(),
                        'tool_name': 'Flipper Zero RF Signal Analyzer',
                        'tool_version': '1.0.0',
                        'engineer': 'Boeing RCS Engineering Application'
                    },
                    'file_metadata': {
                        'original_file': self.current_data['file_name'],
                        'file_path': self.current_data['file_path'],
                        'frequency_hz': self.current_data['frequency'],
                        'protocol': self.current_data['protocol'],
                        'modulation': self.current_data['modulation'],
                        'preset': self.current_data['preset'],
                        'key': self.current_data['key']
                    },
                    'rf_signal_analysis': self.analysis_results,
                    'raw_pulse_data': {
                        'pulse_durations_us': self.current_data['pulse_durations'][:100],  # First 100 for size
                        'total_pulses': len(self.current_data['pulse_durations'])
                    }
                }
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(export_data, f, indent=2, ensure_ascii=False)
                
                self.status_var.set(f"JSON saved: {Path(file_path).name}")
                messagebox.showinfo("Export Success", f"RF analysis report saved to:\n{file_path}")
            except Exception as e:
                error_msg = f"Failed to save JSON: {str(e)}"
                self.status_var.set("Export failed")
                messagebox.showerror("Export Error", error_msg)
    
    def run(self):
        """Start the GUI application."""
        # Initialize with empty state
        self.clear_analysis()
        
        # Start the main loop
        self.root.mainloop()


def create_sample_sub_file():
    """Create a sample .sub file for testing purposes."""
    sample_content = """Filetype: Flipper SubGhz RAW File
Version: 1
Frequency: 433920000
Preset: FuriHalSubGhzPresetOok270Async
Protocol: Princeton
Bit: 24
Key: 00 00 00 00 00 11 86 84
TE: 400
RAW_Data: 1288 400 1288 400 400 1288 400 1288 1288 400 400 1288 1288 400 400 1288 400 1288 1288 400 1288 400 400 1288 400 1288 400 1288 1288 12400
RAW_Data: 1288 400 1288 400 400 1288 400 1288 1288 400 400 1288 1288 400 400 1288 400 1288 1288 400 1288 400 400 1288 400 1288 400 1288 1288 12400
"""
    
    with open('sample_garage_door.sub', 'w') as f:
        f.write(sample_content)
    
    print("Sample .sub file created: sample_garage_door.sub")


if __name__ == "__main__":
    # Check for required dependencies
    try:
        import tkinterdnd2 as tkdnd
    except ImportError:
        print("Installing required dependency: tkinterdnd2...")
        import subprocess
        import sys
        subprocess.check_call([sys.executable, "-m", "pip", "install", "tkinterdnd2"])
        import tkinterdnd2 as tkdnd
    
    # Create sample file if it doesn't exist
    if not os.path.exists('sample_garage_door.sub'):
        create_sample_sub_file()
    
    # Start the application
    app = FlipperSubAnalyzerGUI()
    app.run()