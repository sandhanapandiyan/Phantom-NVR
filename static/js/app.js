/**
 * NVR System - Frontend Application
 * Handles UI interactions, API calls, and real-time updates
 */

class NVRApp {
    constructor() {
        this.cameras = [];
        this.currentView = 'live';
        this.selectedCamera = null;
        this.selectedDate = null;
        this.timelineData = null;
        this.currentSegmentIndex = -1;
        this.socket = null;
        this.isAutoPlayEnabled = true;
        this.playbackState = 'stopped'; // stopped, playing, paused

        this.init();
    }

    init() {
        this.initSocketIO();
        this.initEventListeners();

        // Set default date to today
        const today = new Date().toISOString().split('T')[0];
        const dateInput = document.getElementById('playback-date');
        dateInput.value = today;

        // Set max to tomorrow to ensure today is enabled in the calendar picker
        const tomorrow = new Date();
        tomorrow.setDate(tomorrow.getDate() + 1);
        dateInput.max = tomorrow.toISOString().split('T')[0];
        dateInput.min = '2020-01-01'; // Allow dates from far back

        this.selectedDate = today;

        this.loadCameras();
        this.loadSettings(); // Load settings on startup
        this.updateSystemStatus();

        // Update system status every 10 seconds
        setInterval(() => this.updateSystemStatus(), 10000);
    }

    initSocketIO() {
        this.socket = io();

        this.socket.on('connect', () => {
            console.log('Connected to server');
        });

        this.socket.on('disconnect', () => {
            console.log('Disconnected from server');
        });

        this.socket.on('frame_data', (data) => {
            this.updateCameraFrame(data.camera_id, data.frame);
        });
    }

    initEventListeners() {
        // Navigation
        document.querySelectorAll('.nav-item').forEach(item => {
            item.addEventListener('click', (e) => {
                this.switchView(e.currentTarget.dataset.view);
            });
        });

        // Add camera buttons (with null checks)
        const addCameraBtn = document.getElementById('add-camera-btn');
        if (addCameraBtn) {
            addCameraBtn.addEventListener('click', () => {
                this.showAddCameraModal();
            });
        }

        const addCameraBtn2 = document.getElementById('add-camera-btn-2');
        if (addCameraBtn2) {
            addCameraBtn2.addEventListener('click', () => {
                this.showAddCameraModal();
            });
        }

        // Modal controls
        document.getElementById('close-modal').addEventListener('click', () => {
            this.hideAddCameraModal();
        });

        document.getElementById('cancel-add').addEventListener('click', () => {
            this.hideAddCameraModal();
        });

        // Validation button
        const validateBtn = document.getElementById('validate-btn');
        if (validateBtn) {
            validateBtn.addEventListener('click', () => {
                this.validateCameraUrl();
            });
        }

        // Reset validation on input change
        const rtspInput = document.getElementById('rtsp-url');
        if (rtspInput) {
            rtspInput.addEventListener('input', () => {
                const submitBtn = document.getElementById('submit-add-btn');
                const resultDiv = document.getElementById('validation-result');
                if (submitBtn) submitBtn.disabled = true;
                if (resultDiv) resultDiv.style.display = 'none';
            });
        }

        // Add camera form
        document.getElementById('add-camera-form').addEventListener('submit', (e) => {
            e.preventDefault();
            this.addCamera();
        });

        // Playback controls
        document.getElementById('playback-camera-select').addEventListener('change', (e) => {
            this.selectedCamera = e.target.value;
            this.loadTimeline();
        });

        document.getElementById('playback-date').addEventListener('change', (e) => {
            this.selectedDate = e.target.value;
            this.loadTimeline();
        });

        // Add time picker improvements
        this.initTimePickerUI();

        // Export controls
        document.getElementById('export-btn').addEventListener('click', () => {
            this.showExportModal();
        });

        document.getElementById('close-export-modal').addEventListener('click', () => {
            this.hideExportModal();
        });

        document.getElementById('cancel-export').addEventListener('click', () => {
            this.hideExportModal();
        });

        document.getElementById('export-form').addEventListener('submit', (e) => {
            e.preventDefault();
            this.exportVideo();
        });

        // Quick export button
        document.getElementById('quick-export-btn').addEventListener('click', () => {
            this.quickExportVideo();
        });

        // Layout controls for camera grid
        document.querySelectorAll('.layout-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                this.setGridLayout(btn.dataset.layout);
            });
        });

        // Click outside modal to close
        document.querySelectorAll('.modal').forEach(modal => {
            modal.addEventListener('click', (e) => {
                if (e.target === modal) {
                    modal.classList.remove('active');
                }
            });
        });

        // Enhanced Continuous Playback
        const videoPlayer = document.getElementById('playback-video');
        if (videoPlayer) {
            videoPlayer.addEventListener('ended', () => {
                this.playbackState = 'stopped';
                if (this.isAutoPlayEnabled) {
                    this.playNextSegment();
                }
            });

            // Handle playback state changes
            videoPlayer.addEventListener('play', () => {
                this.playbackState = 'playing';
            });

            videoPlayer.addEventListener('pause', () => {
                this.playbackState = 'paused';
            });

            // Error handling for playback to automatically skip bad segments
            videoPlayer.addEventListener('error', (e) => {
                console.warn("Video playback error, attempting next segment...");
                if (this.isAutoPlayEnabled) {
                    setTimeout(() => this.playNextSegment(), 1000);
                }
            });
        }
    }

    initTimePickerUI() {
        // Enhance time picker with better date navigation and time selection
        const dateInput = document.getElementById('playback-date');
        if (!dateInput) return;

        // Allow today's date
        const today = new Date().toISOString().split('T')[0];
        dateInput.max = today; // Allow current date and earlier

        // Add date picker with recording indicators
        dateInput.addEventListener('focus', () => {
            this.showDatePickerWithRecordingDates();
        });

        // Enhance export time pickers
        const startTimeInput = document.getElementById('export-start-time');
        const endTimeInput = document.getElementById('export-end-time');

        if (startTimeInput && endTimeInput) {
            startTimeInput.addEventListener('change', () => {
                // Auto-set end time to 1 hour later if not set
                if (!endTimeInput.value) {
                    const start = new Date(startTimeInput.value);
                    start.setHours(start.getHours() + 1);
                    endTimeInput.value = start.toISOString().slice(0, 16);
                }
            });
        }
    }

    async showDatePickerWithRecordingDates() {
        // Fetch available recording dates for the selected camera
        if (!this.selectedCamera) return;

        try {
            const response = await fetch(`/api/recordings/available-dates/${this.selectedCamera}`);
            const data = await response.json();

            if (data.dates) {
                // Mark dates with recordings
                this.recordingDates = data.dates;
                this.updateDateInputStyle();
                this.renderAvailableDatesList();

                // Update status message
                const statusEl = document.getElementById('recording-status');
                if (statusEl) {
                    statusEl.textContent = `${data.dates.length} dates with recordings`;
                    statusEl.classList.add('has-recording');
                }
            }
        } catch (error) {
            console.warn('Could not fetch available dates:', error);
            const statusEl = document.getElementById('recording-status');
            if (statusEl) {
                statusEl.textContent = 'Could not load available dates';
                statusEl.classList.remove('has-recording');
            }
        }
    }

    renderAvailableDatesList() {
        const container = document.getElementById('available-dates-list');
        if (!container) return;

        if (!this.recordingDates || this.recordingDates.length === 0) {
            container.innerHTML = '<span class="no-dates-text">No recordings available</span>';
            return;
        }

        container.innerHTML = '';

        // Show last 10 dates (most recent first)
        const datesToShow = this.recordingDates.slice(0, 10);

        datesToShow.forEach(dateStr => {
            const chip = document.createElement('div');
            chip.className = 'date-chip';
            if (dateStr === this.selectedDate) {
                chip.classList.add('active');
            }

            // Format date nicely (e.g., "Dec 15")
            const date = new Date(dateStr);
            const monthDay = date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });

            chip.innerHTML = `
                <span class="date-indicator"></span>
                <span>${monthDay}</span>
            `;
            chip.title = dateStr;

            chip.addEventListener('click', () => {
                this.selectedDate = dateStr;
                document.getElementById('playback-date').value = dateStr;
                this.updateDateInputStyle();
                this.renderAvailableDatesList();
                this.loadTimeline();
            });

            container.appendChild(chip);
        });

        // If more than 10 dates, show indicator
        if (this.recordingDates.length > 10) {
            const moreIndicator = document.createElement('span');
            moreIndicator.className = 'no-dates-text';
            moreIndicator.textContent = `+${this.recordingDates.length - 10} more`;
            container.appendChild(moreIndicator);
        }
    }

    updateDateInputStyle() {
        const dateInput = document.getElementById('playback-date');
        if (!dateInput || !this.recordingDates) return;

        const statusEl = document.getElementById('recording-status');

        // Check if selected date has recordings
        if (this.recordingDates.includes(this.selectedDate)) {
            dateInput.style.borderColor = 'var(--success-color)';
            dateInput.title = `Recording available on ${this.selectedDate}`;
            if (statusEl) {
                statusEl.textContent = `Recording available`;
                statusEl.classList.add('has-recording');
            }
        } else {
            dateInput.style.borderColor = '';
            dateInput.title = `No recording on ${this.selectedDate}`;
            if (statusEl) {
                statusEl.textContent = `No recording on selected date`;
                statusEl.classList.remove('has-recording');
            }
        }

        // Update available dates list
        this.renderAvailableDatesList();
    }

    renderTimeline() {
        const container = document.getElementById('timeline');
        if (!container) return;
        container.innerHTML = '';

        if (!this.timelineData || !this.timelineData.segments || this.timelineData.segments.length === 0) {
            container.innerHTML = '<div class="no-recordings">No recordings found for this date.</div>';
            return;
        }

        // Add playback controls at the top
        const controlsDiv = document.createElement('div');
        controlsDiv.className = 'timeline-playback-controls';

        // Auto-play toggle
        const autoPlayLabel = document.createElement('label');
        autoPlayLabel.style.cssText = 'display: flex; align-items: center; gap: 6px; cursor: pointer; font-weight: 500;';

        const autoPlayCheckbox = document.createElement('input');
        autoPlayCheckbox.type = 'checkbox';
        autoPlayCheckbox.checked = this.isAutoPlayEnabled;
        autoPlayCheckbox.addEventListener('change', (e) => {
            this.isAutoPlayEnabled = e.target.checked;
            this.showToast(e.target.checked ? 'Auto-play enabled' : 'Auto-play disabled', 'info');
        });

        autoPlayLabel.appendChild(autoPlayCheckbox);
        autoPlayLabel.appendChild(document.createTextNode('Auto-play'));
        controlsDiv.appendChild(autoPlayLabel);

        // Play all from start button
        const playAllBtn = document.createElement('button');
        playAllBtn.textContent = '▶ Play All';
        playAllBtn.className = 'btn btn-primary btn-sm';
        playAllBtn.addEventListener('click', () => {
            this.currentSegmentIndex = -1;
            this.isAutoPlayEnabled = true;
            autoPlayCheckbox.checked = true;
            this.playRecording(0);
        });
        controlsDiv.appendChild(playAllBtn);

        // Recording info
        const segments = this.timelineData.segments;
        const totalDuration = segments.reduce((sum, seg) => sum + seg.duration, 0);
        const hours = Math.floor(totalDuration / 3600);
        const minutes = Math.floor((totalDuration % 3600) / 60);

        const infoSpan = document.createElement('span');
        infoSpan.style.cssText = 'margin-left: auto; font-size: 12px; color: var(--text-secondary); font-weight: 500;';
        infoSpan.innerHTML = `<span style="color: #00f2fe;">●</span> ${segments.length} segments • ${hours}h ${minutes}m recording`;
        controlsDiv.appendChild(infoSpan);

        container.appendChild(controlsDiv);

        // Create DVR-style horizontal timeline
        const timelineWrapper = document.createElement('div');
        timelineWrapper.className = 'dvr-timeline-wrapper';

        // Timeline header with hours
        const headerDiv = document.createElement('div');
        headerDiv.className = 'dvr-timeline-header';

        const startTime = new Date(segments[0].start_time);
        const endTime = new Date(segments[segments.length - 1].start_time);
        endTime.setSeconds(endTime.getSeconds() + segments[segments.length - 1].duration);

        const startHour = startTime.getHours();
        const endHour = endTime.getHours();

        // Create hour markers
        for (let h = startHour; h <= endHour && h < 24; h++) {
            const hourLabel = document.createElement('div');
            hourLabel.className = 'dvr-hour-label';
            hourLabel.textContent = String(h).padStart(2, '0') + ':00';
            headerDiv.appendChild(hourLabel);
        }

        timelineWrapper.appendChild(headerDiv);

        // Timeline bar with segments
        const barDiv = document.createElement('div');
        barDiv.className = 'dvr-timeline-bar';

        segments.forEach((segment, index) => {
            const segmentEl = document.createElement('div');
            segmentEl.className = 'dvr-segment';
            segmentEl.id = `segment-${index}`;

            const segStart = new Date(segment.start_time);
            const segDuration = segment.duration;

            // Calculate position and width based on time
            const timeFromStart = (segStart - startTime) / 1000; // seconds
            const position = (timeFromStart / ((endTime - startTime) / 1000)) * 100;
            const width = (segDuration / ((endTime - startTime) / 1000)) * 100;

            segmentEl.style.cssText = `
                position: absolute;
                left: ${position}%;
                width: ${width}%;
                height: 100%;
                background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
                border: 1px solid rgba(255, 255, 255, 0.2);
                cursor: pointer;
                transition: all 0.2s;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 10px;
                color: white;
                font-weight: 600;
                overflow: hidden;
            `;

            // Time label on segment
            const timeLabel = segStart.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
            segmentEl.textContent = timeLabel;
            segmentEl.title = `${timeLabel} (${segDuration}s)`;

            // Hover effect
            segmentEl.addEventListener('mouseenter', () => {
                segmentEl.style.background = 'linear-gradient(90deg, #f093fb 0%, #f5576c 100%)';
                segmentEl.style.boxShadow = '0 0 10px rgba(102, 126, 234, 0.5)';
                segmentEl.style.zIndex = '10';
            });

            segmentEl.addEventListener('mouseleave', () => {
                if (this.currentSegmentIndex !== index) {
                    segmentEl.style.background = 'linear-gradient(90deg, #667eea 0%, #764ba2 100%)';
                    segmentEl.style.boxShadow = 'none';
                    segmentEl.style.zIndex = '1';
                }
            });

            segmentEl.addEventListener('click', () => {
                this.playRecording(index);
            });

            barDiv.appendChild(segmentEl);
        });

        // Add playhead indicator
        const playhead = document.createElement('div');
        playhead.id = 'dvr-playhead';
        playhead.style.cssText = `
            position: absolute;
            top: 0;
            left: 0;
            width: 2px;
            height: 100%;
            background: #00f2fe;
            box-shadow: 0 0 10px #00f2fe;
            opacity: 0;
            transition: opacity 0.3s;
        `;
        barDiv.appendChild(playhead);

        timelineWrapper.appendChild(barDiv);
        container.appendChild(timelineWrapper);

        // Add list view as secondary option
        const listToggle = document.createElement('div');
        listToggle.style.cssText = 'margin-top: 16px; padding-top: 16px; border-top: 1px solid rgba(255, 255, 255, 0.1);';

        const listTitle = document.createElement('h4');
        listTitle.textContent = '📋 Segment List View';
        listTitle.style.cssText = 'margin-bottom: 8px; font-size: 13px; color: var(--text-secondary);';
        listToggle.appendChild(listTitle);

        const listContainer = document.createElement('div');
        listContainer.className = 'dvr-segment-list';

        segments.forEach((segment, index) => {
            const itemEl = document.createElement('div');
            itemEl.className = 'dvr-segment-item';
            itemEl.id = `list-segment-${index}`;

            const startTime = new Date(segment.start_time);
            const timeStr = startTime.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
            const durationMin = (segment.duration / 60).toFixed(1);

            itemEl.innerHTML = `
                <div class="dvr-item-time">${timeStr}</div>
                <div class="dvr-item-duration">${durationMin}m</div>
                <div class="dvr-item-size">${(segment.size / 1024 / 1024).toFixed(1)}MB</div>
            `;

            itemEl.addEventListener('click', () => {
                this.playRecording(index);
            });

            listContainer.appendChild(itemEl);
        });

        listToggle.appendChild(listContainer);
        container.appendChild(listToggle);
    }

    playRecording(index) {
        if (!this.timelineData || !this.timelineData.segments || index < 0 || index >= this.timelineData.segments.length) {
            console.log("Invalid segment index or no timeline data");
            return;
        }

        this.currentSegmentIndex = index;
        const segment = this.timelineData.segments[index];
        const videoPlayer = document.getElementById('playback-video');

        if (!videoPlayer) return;

        const recordingId = segment.filename.replace('.mp4', '');
        const videoUrl = `/api/playback/${this.selectedCamera}/${recordingId}`;

        // Set the video source
        videoPlayer.src = videoUrl;

        // Update playback info
        const startTime = new Date(segment.start_time);
        const segmentInfo = `${startTime.toLocaleTimeString()} (${segment.duration}s)`;
        console.log(`Playing segment ${index + 1} of ${this.timelineData.segments.length}: ${segmentInfo}`);

        videoPlayer.play().catch(e => {
            console.error("Play error:", e);
            // Try next segment on error
            if (this.isAutoPlayEnabled) {
                this.playNextSegment();
            }
        });

        document.getElementById('video-overlay').classList.add('hidden');
        this.highlightActiveSegment();
    }

    playNextSegment() {
        if (!this.timelineData || !this.timelineData.segments) {
            console.log("No timeline data available");
            return;
        }

        if (this.currentSegmentIndex !== -1 && this.currentSegmentIndex + 1 < this.timelineData.segments.length) {
            this.showToast(`Playing next segment (${this.currentSegmentIndex + 2}/${this.timelineData.segments.length})...`, 'info');
            this.playRecording(this.currentSegmentIndex + 1);
        } else if (this.currentSegmentIndex === this.timelineData.segments.length - 1) {
            // End of current timeline reached - show message
            this.showToast("End of recordings for this date. Check other dates.", 'info');
            this.playbackState = 'stopped';
        } else {
            console.log("Invalid state for playing next segment");
        }
    }

    highlightActiveSegment() {
        // Remove active class from all DVR segments and list items
        document.querySelectorAll('.dvr-segment').forEach(el => el.classList.remove('active'));
        document.querySelectorAll('.dvr-segment-item').forEach(el => el.classList.remove('active'));

        // Add to current in timeline bar
        const currentSegmentEl = document.getElementById(`segment-${this.currentSegmentIndex}`);
        if (currentSegmentEl) {
            currentSegmentEl.classList.add('active');
        }

        // Add to current in list view
        const currentListEl = document.getElementById(`list-segment-${this.currentSegmentIndex}`);
        if (currentListEl) {
            currentListEl.classList.add('active');
            currentListEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }

        // Update playhead position in timeline
        if (currentSegmentEl) {
            const playhead = document.getElementById('dvr-playhead');
            if (playhead) {
                const position = currentSegmentEl.offsetLeft + (currentSegmentEl.offsetWidth / 2);
                playhead.style.left = position + 'px';
                playhead.style.opacity = '1';
            }
        }
    }

    async loadExports() {
        const container = document.getElementById('exports-list');
        if (!container) return;

        container.innerHTML = '<div class="exports-loading">Loading exports...</div>';

        try {
            const response = await fetch('/api/exports');
            const data = await response.json();

            if (!data.exports || data.exports.length === 0) {
                container.innerHTML = `
                    <div class="exports-empty">
                        <div style="font-size: 48px; margin-bottom: 16px;">📭</div>
                        <p>No exported videos yet</p>
                        <small>Use the Playback page to export video segments</small>
                    </div>
                `;
                return;
            }

            container.innerHTML = '';

            data.exports.forEach(file => {
                const item = document.createElement('div');
                item.className = 'export-item';

                const sizeMB = (file.size / (1024 * 1024)).toFixed(2);
                const date = new Date(file.modified * 1000);
                const dateStr = date.toLocaleDateString() + ' ' + date.toLocaleTimeString();

                item.innerHTML = `
                    <div class="export-info">
                        <div class="export-name">${file.name}</div>
                        <div class="export-meta">${sizeMB} MB • ${dateStr}</div>
                    </div>
                    <div class="export-actions">
                        <a href="/api/download/${file.name}" class="btn btn-primary btn-sm" download>
                            Download
                        </a>
                    </div>
                `;

                container.appendChild(item);
            });

        } catch (error) {
            console.error('Error loading exports:', error);
            container.innerHTML = `
                <div class="exports-empty">
                    <p>Error loading exports</p>
                    <small>${error.message}</small>
                </div>
            `;
        }
    }

    showExportModal() {
        if (!this.selectedCamera) {
            this.showToast('Please select a camera first', 'warning');
            return;
        }
        document.getElementById('export-modal').classList.add('active');
    }

    hideExportModal() {
        document.getElementById('export-modal').classList.remove('active');
    }

    async exportVideo() {
        const startTime = document.getElementById('export-start-time').value;
        const endTime = document.getElementById('export-end-time').value;

        if (!startTime || !endTime) {
            this.showToast('Please select both start and end times', 'warning');
            return;
        }

        try {
            this.showToast('Starting export...', 'info');

            // Convert datetime-local format (YYYY-MM-DDTHH:mm) to ISO format (YYYY-MM-DDTHH:mm:ss)
            const startISO = startTime.includes('T') ? startTime + ':00' : startTime + 'T00:00:00';
            const endISO = endTime.includes('T') ? endTime + ':00' : endTime + 'T00:00:00';

            const response = await fetch(`/api/export/${this.selectedCamera}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    start_time: startISO,
                    end_time: endISO
                })
            });

            const result = await response.json();

            if (result.success) {
                this.showToast('Export successful! Downloading...', 'success');
                window.location.href = result.download_url;
                this.hideExportModal();
            } else {
                this.showToast('Export failed: ' + (result.error || 'Unknown error'), 'error');
                console.error('Export error:', result);
            }
        } catch (error) {
            console.error('Error exporting:', error);
            this.showToast('Error requesting export: ' + error.message, 'error');
        }
    }

    async quickExportVideo() {
        const startTime = document.getElementById('export-start-time').value;
        const endTime = document.getElementById('export-end-time').value;

        if (!startTime || !endTime) {
            this.showToast('Please select both start and end times', 'warning');
            return;
        }

        try {
            this.showToast('⏳ Preparing export... merging segments', 'info');

            // Convert datetime-local format (YYYY-MM-DDTHH:mm) to ISO format (YYYY-MM-DDTHH:mm:ss)
            const startISO = startTime.includes('T') ? startTime + ':00' : startTime + 'T00:00:00';
            const endISO = endTime.includes('T') ? endTime + ':00' : endTime + 'T00:00:00';

            const response = await fetch(`/api/quick-export/${this.selectedCamera}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    start_time: startISO,
                    end_time: endISO
                })
            });

            if (!response.ok) {
                const errorData = await response.json();
                this.showToast('❌ Export failed: ' + (errorData.error || 'Unknown error'), 'error');
                console.error('Export error:', errorData);
                return;
            }

            // Get filename from response headers if available
            const contentDisposition = response.headers.get('content-disposition');
            let filename = 'export.mp4';
            if (contentDisposition) {
                const matches = contentDisposition.match(/filename="([^"]+)"/);
                if (matches) filename = matches[1];
            }

            // Show downloading message
            this.showToast('📥 Downloading merged video...', 'info');

            // Create a blob and trigger download
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const link = document.createElement('a');
            link.href = url;
            link.download = filename;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            window.URL.revokeObjectURL(url);

            this.showToast('✅ Export downloaded successfully! File: ' + filename, 'success');
            this.hideExportModal();
        } catch (error) {
            console.error('Error with quick export:', error);
            this.showToast('❌ Export error: ' + error.message, 'error');
        }
    }

    async loadSettings() {
        console.time('loadSettings');
        try {
            const response = await fetch('/api/settings');
            const settings = await response.json();

            if (settings) {
                // Populate Form
                if (document.getElementById('segment-duration'))
                    document.getElementById('segment-duration').value = settings.segment_duration;
                if (document.getElementById('video-format'))
                    document.getElementById('video-format').value = settings.video_format;
                if (document.getElementById('retention-days'))
                    document.getElementById('retention-days').value = settings.retention_days;
                if (document.getElementById('video-codec'))
                    document.getElementById('video-codec').value = settings.video_codec || 'copy';
                if (document.getElementById('audio-codec'))
                    document.getElementById('audio-codec').value = settings.audio_codec || 'aac';

                // Populate Summary
                this.updateSettingsSummary(settings);
            }
        } catch (error) {
            console.error('Error loading settings:', error);
            this.showToast('Failed to load settings', 'error');
        } finally {
            console.timeEnd('loadSettings');
        }
    }

    updateSettingsSummary(settings) {
        if (!document.getElementById('summary-duration')) return;

        // Duration
        const duration = parseInt(settings.segment_duration);
        if (duration >= 60) {
            const minutes = duration / 60;
            document.getElementById('summary-duration').textContent = `${minutes} ${minutes === 1 ? 'Minute' : 'Minutes'}`;
        } else {
            document.getElementById('summary-duration').textContent = `${duration} Seconds`;
        }

        // Retention
        document.getElementById('summary-retention').textContent = `${settings.retention_days} Days`;

        // Format
        document.getElementById('summary-format').textContent = settings.video_format.toUpperCase();

        // Video Codec
        const vCodecMap = {
            'copy': 'Copy (Direct)',
            'libx264': 'H.264'
        };
        document.getElementById('summary-video-codec').textContent = vCodecMap[settings.video_codec] || settings.video_codec;

        // Audio Codec
        const aCodecMap = {
            'aac': 'AAC',
            'mp3': 'MP3',
            'copy': 'Copy',
            'an': 'No Audio'
        };
        document.getElementById('summary-audio-codec').textContent = aCodecMap[settings.audio_codec] || settings.audio_codec;
    }

    async saveSettings() {
        const settings = {
            segment_duration: document.getElementById('segment-duration').value,
            video_format: document.getElementById('video-format').value,
            retention_days: document.getElementById('retention-days').value,
            video_codec: document.getElementById('video-codec').value,
            audio_codec: document.getElementById('audio-codec').value
        };

        try {
            const response = await fetch('/api/settings', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(settings)
            });

            const result = await response.json();

            if (result.success) {
                this.showToast('Settings saved successfully', 'success');
                // Refresh settings and summary
                await this.loadSettings();
            } else {
                this.showToast('Failed to save settings: ' + result.error, 'error');
            }
        } catch (error) {
            console.error('Error saving settings:', error);
            this.showToast('Failed to save settings', 'error');
        }
    }

    async loadTimeline() {
        if (!this.selectedCamera || !this.selectedDate) {
            console.log("Camera or date not selected");
            return;
        }

        try {
            const response = await fetch(`/api/timeline/${this.selectedCamera}?date=${this.selectedDate}`);
            const data = await response.json();

            this.timelineData = data;
            this.currentSegmentIndex = -1;
            this.renderTimeline();

            // Update date indicator
            this.updateDateInputStyle();

            // Enable export button if there are segments
            const exportBtn = document.getElementById('export-btn');
            if (exportBtn) {
                exportBtn.disabled = !data.segments || data.segments.length === 0;
            }
        } catch (error) {
            console.error('Error loading timeline:', error);
            this.showToast('Failed to load timeline', 'error');
        }
    }

    async loadCameras() {
        try {
            const response = await fetch('/api/cameras');
            const cameras = await response.json();

            this.cameras = cameras;

            // Update camera select dropdowns
            const select = document.getElementById('playback-camera-select');
            if (select) {
                select.innerHTML = '<option value="">Select Camera</option>';
                cameras.forEach(camera => {
                    const option = document.createElement('option');
                    option.value = camera.id;
                    option.textContent = camera.name;
                    select.appendChild(option);
                });

                // Add change listener to load available dates
                select.addEventListener('change', async () => {
                    if (select.value) {
                        await this.showDatePickerWithRecordingDates();
                    }
                });
            }

            // Render live view cameras
            this.renderLiveCameras();
            this.renderCamerasList();
        } catch (error) {
            console.error('Error loading cameras:', error);
            this.showToast('Failed to load cameras', 'error');
        }
    }

    renderLiveCameras() {
        const container = document.getElementById('camera-grid');
        if (!container) return;

        container.innerHTML = '';

        if (this.cameras.length === 0) {
            container.innerHTML = '<div style="grid-column: 1/-1; text-align: center; padding: 3rem; color: var(--text-secondary);">No cameras configured. Add a camera to get started.</div>';
            return;
        }

        this.cameras.forEach(camera => {
            const card = document.createElement('div');
            card.className = 'camera-card';
            card.dataset.cameraId = camera.id;
            card.innerHTML = `
                <div class="camera-video" style="position: relative; width: 100%; aspect-ratio: 16/9; background: #111; overflow: hidden; cursor: pointer;">
                    <img src="/stream/${camera.id}" 
                         alt="${camera.name}"
                         style="width: 100%; height: 100%; object-fit: cover; object-position: center; transition: filter 0.3s ease;"
                         loading="lazy"
                         class="camera-stream-img">
                    <div class="camera-offline-overlay" style="position: absolute; top: 0; left: 0; right: 0; bottom: 0; display: none; flex-direction: column; align-items: center; justify-content: center; background: #111; color: #666;">
                        <div style="font-size: 48px; margin-bottom: 16px;">📷</div>
                        <div style="font-size: 16px; font-weight: 600; margin-bottom: 8px;">Camera Connecting...</div>
                        <div style="font-size: 12px; color: #555;">Please wait while we establish connection</div>
                        <div class="connection-spinner" style="margin-top: 16px; width: 24px; height: 24px; border: 2px solid #333; border-top-color: #00f2fe; border-radius: 50%; animation: spin 1s linear infinite;"></div>
                    </div>
                    <div class="camera-card-overlay">
                        <button class="camera-action-btn maximize-btn" title="Maximize">
                            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <path d="M8 3H5a2 2 0 0 0-2 2v3m18 0V5a2 2 0 0 0-2-2h-3m0 18h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3"></path>
                            </svg>
                        </button>
                    </div>
                    <div class="camera-status-badge" style="position: absolute; top: 8px; left: 8px; padding: 4px 8px; background: rgba(0,0,0,0.7); border-radius: 4px; font-size: 10px; color: #888; display: none;">
                        Connecting...
                    </div>
                </div>
                
                <div style="padding: 1rem; border-top: 1px solid var(--border-color);">
                    <div style="font-weight: 600; font-size: 1rem; margin-bottom: 0.75rem; word-break: break-word;">${camera.name}</div>
                    
                    <div style="display: flex; gap: 1rem; font-size: 12px; color: var(--text-secondary);">
                        <div class="streaming-status" style="display: flex; align-items: center; gap: 4px;">
                            <span class="status-dot" style="width: 6px; height: 6px; border-radius: 50%; background: ${camera.streaming ? 'var(--success-color)' : '#666'};"></span>
                            <span class="status-text">${camera.streaming ? 'Streaming' : 'Connecting...'}</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 4px;">
                            <span style="width: 6px; height: 6px; border-radius: 50%; background: ${camera.recording ? 'var(--danger-color)' : '#666'};"></span>
                            ${camera.recording ? 'Recording' : 'Idle'}
                        </div>
                    </div>
                </div>
            `;

            // Add hover audio effect
            const videoContainer = card.querySelector('.camera-video');
            const streamImg = card.querySelector('.camera-stream-img');
            const offlineOverlay = card.querySelector('.camera-offline-overlay');
            const statusBadge = card.querySelector('.camera-status-badge');
            const streamingStatus = card.querySelector('.streaming-status');

            // Handle stream image errors (camera offline)
            let retryCount = 0;
            const maxRetries = 5;

            streamImg.addEventListener('error', () => {
                // Show offline overlay
                offlineOverlay.style.display = 'flex';
                streamImg.style.opacity = '0';
                statusBadge.style.display = 'block';
                statusBadge.textContent = 'Connecting...';

                // Update status indicator
                const statusDot = streamingStatus.querySelector('.status-dot');
                const statusText = streamingStatus.querySelector('.status-text');
                if (statusDot) statusDot.style.background = '#f59e0b';
                if (statusText) statusText.textContent = 'Connecting...';

                // Retry loading after a delay
                if (retryCount < maxRetries) {
                    retryCount++;
                    setTimeout(() => {
                        streamImg.src = `/stream/${camera.id}?t=${Date.now()}`;
                    }, 5000); // Retry every 5 seconds
                } else {
                    // After max retries, slow down
                    statusBadge.textContent = 'Camera Offline';
                    offlineOverlay.querySelector('div:nth-child(2)').textContent = 'Camera Offline';
                    offlineOverlay.querySelector('div:nth-child(3)').textContent = 'Will retry automatically';
                    if (statusText) statusText.textContent = 'Offline';
                    if (statusDot) statusDot.style.background = '#666';

                    setTimeout(() => {
                        retryCount = 0;
                        streamImg.src = `/stream/${camera.id}?t=${Date.now()}`;
                    }, 30000); // Retry every 30 seconds after giving up
                }
            });

            // Handle successful stream load
            streamImg.addEventListener('load', () => {
                offlineOverlay.style.display = 'none';
                streamImg.style.opacity = '1';
                statusBadge.style.display = 'none';
                retryCount = 0;

                // Update status indicator  
                const statusDot = streamingStatus.querySelector('.status-dot');
                const statusText = streamingStatus.querySelector('.status-text');
                if (statusDot) statusDot.style.background = 'var(--success-color)';
                if (statusText) statusText.textContent = 'Streaming';
            });

            videoContainer.addEventListener('mouseenter', () => {
                streamImg.style.filter = 'brightness(0.8)';
            });

            videoContainer.addEventListener('mouseleave', () => {
                streamImg.style.filter = 'brightness(1)';
            });

            const maximizeBtn = card.querySelector('.maximize-btn');
            maximizeBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                this.toggleMaximize(card);
            });

            container.appendChild(card);
        });
    }

    toggleMaximize(cameraCard) {
        const isMaximized = cameraCard.classList.contains('camera-card--maximized');
        const body = document.body;
        const btn = cameraCard.querySelector('.maximize-btn');

        if (isMaximized) {
            cameraCard.classList.remove('camera-card--maximized');
            body.classList.remove('camera-maximized-view');
            btn.title = 'Maximize';
            btn.innerHTML = `
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M8 3H5a2 2 0 0 0-2 2v3m18 0V5a2 2 0 0 0-2-2h-3m0 18h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3"></path>
                </svg>
            `;
        } else {
            // Minimize any other maximized card first
            const currentlyMaximized = document.querySelector('.camera-card--maximized');
            if (currentlyMaximized) {
                this.toggleMaximize(currentlyMaximized);
            }

            cameraCard.classList.add('camera-card--maximized');
            body.classList.add('camera-maximized-view');
            btn.title = 'Minimize';
            btn.innerHTML = `
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M8 3v3a2 2 0 0 1-2 2H3m18 0h-3a2 2 0 0 1-2-2V3m0 18v-3a2 2 0 0 1 2-2h3M3 16h3a2 2 0 0 1 2 2v3"></path>
                </svg>
            `;
        }
    }

    setGridLayout(layout) {
        const grid = document.getElementById('camera-grid');
        if (!grid) return;

        // Update grid layout attribute
        grid.dataset.layout = layout;

        // Update button states
        document.querySelectorAll('.layout-btn').forEach(btn => {
            if (btn.dataset.layout === layout) {
                btn.classList.add('active');
            } else {
                btn.classList.remove('active');
            }
        });
    }

    switchView(view) {
        this.currentView = view;

        // Update active nav item
        document.querySelectorAll('.nav-item').forEach(item => item.classList.remove('active'));
        document.querySelector(`[data-view="${view}"]`).classList.add('active');

        // Hide all sections
        document.querySelectorAll('.view-section').forEach(section => section.classList.remove('active'));

        // Show selected section
        document.getElementById(`${view}-view`).classList.add('active');

        // Load data based on view
        if (view === 'failsafe') {
            this.loadFailsafeStatus();
        } else if (view === 'exports') {
            this.loadExports();
        } else if (view === 'cameras') {
            this.renderCamerasList();
        }
    }

    async loadFailsafeStatus() {
        try {
            const response = await fetch('/api/failsafe-status');
            const status = await response.json();

            if (status.error) {
                this.showToast('Could not load failsafe status', 'warning');
                return;
            }

            // Update health bars
            const cpuPercent = status.cpu_percent || 0;
            const memPercent = status.memory_percent || 0;
            const diskPercent = status.disk_percent || 0;

            this.updateHealthBar('cpu', cpuPercent);
            this.updateHealthBar('memory', memPercent);
            this.updateHealthBar('disk', diskPercent);

            // Update monitoring status
            document.getElementById('monitor-running').textContent = status.running ? '✓ Running' : '✗ Stopped';
            document.getElementById('monitor-running').className = status.running ? 'status-badge' : 'status-badge error';
            document.getElementById('cameras-monitored').textContent = status.cameras_monitored || 0;

            // Update recovery attempts
            const recoveryList = document.getElementById('recovery-list');
            const recoveryAttempts = status.recovery_attempts || {};

            if (Object.keys(recoveryAttempts).length === 0) {
                recoveryList.innerHTML = '<p class="empty-message">No recovery attempts yet</p>';
            } else {
                recoveryList.innerHTML = '';
                Object.entries(recoveryAttempts).forEach(([key, count]) => {
                    const item = document.createElement('div');
                    item.className = 'recovery-item';
                    item.innerHTML = `<strong>${key}:</strong> ${count} attempt(s)`;
                    recoveryList.appendChild(item);
                });
            }
        } catch (error) {
            console.error('Error loading failsafe status:', error);
            this.showToast('Error loading failsafe status', 'error');
        }
    }

    updateHealthBar(type, percent) {
        const fill = document.getElementById(`${type}-fill`);
        const value = document.getElementById(`${type}-value`);

        if (!fill || !value) return;

        fill.style.width = Math.min(percent, 100) + '%';
        value.textContent = Math.round(percent) + '%';

        // Change color based on percentage
        fill.classList.remove('warning', 'danger');
        if (percent > 85) {
            fill.classList.add('danger');
        } else if (percent > 70) {
            fill.classList.add('warning');
        }
    }

    renderCamerasList() {
        const container = document.getElementById('cameras-list');
        if (!container) return;

        container.innerHTML = '';

        if (this.cameras.length === 0) {
            container.innerHTML = `
                <div class="empty-cameras">
                    <div style="font-size: 48px; margin-bottom: 16px;">📷</div>
                    <p>No cameras configured</p>
                    <small>Click "Add Camera" to get started</small>
                </div>
            `;
            return;
        }

        // Create grid layout for cameras
        const grid = document.createElement('div');
        grid.className = 'cameras-management-grid';
        grid.style.cssText = 'display: grid; grid-template-columns: repeat(auto-fill, minmax(350px, 1fr)); gap: 16px;';

        this.cameras.forEach(camera => {
            const card = document.createElement('div');
            card.className = 'camera-management-card';
            card.innerHTML = `
                <div class="camera-mgmt-header">
                    <div class="camera-mgmt-preview">
                        <img src="/stream/${camera.id}" alt="${camera.name}" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">
                        <div class="camera-offline-small" style="display:none;">
                            <span>📷</span>
                        </div>
                    </div>
                    <div class="camera-mgmt-info">
                        <div class="camera-mgmt-name">${camera.name}</div>
                        <div class="camera-mgmt-url" title="${camera.rtsp_url}">${camera.rtsp_url}</div>
                        <div class="camera-mgmt-status">
                            <span class="status-badge ${camera.streaming ? 'status-success' : 'status-offline'}">
                                ${camera.streaming ? '● Streaming' : '○ Offline'}
                            </span>
                            <span class="status-badge ${camera.recording ? 'status-recording' : 'status-idle'}">
                                ${camera.recording ? '⏺ Recording' : '○ Idle'}
                            </span>
                        </div>
                    </div>
                </div>
                <div class="camera-mgmt-actions">
                    <button class="btn btn-sm btn-danger" data-action="delete">Delete</button>
                </div>
            `;

            // Add event listeners
            card.querySelector('[data-action="delete"]').addEventListener('click', () => {
                this.deleteCamera(camera.id);
            });

            grid.appendChild(card);
        });

        container.appendChild(grid);
    }

    async toggleStream(cameraId, start) {
        try {
            const endpoint = start ? 'start-stream' : 'stop-stream';
            const response = await fetch(`/api/cameras/${cameraId}/${endpoint}`, { method: 'POST' });
            const result = await response.json();
            if (result.success) {
                this.showToast(`Stream ${start ? 'started' : 'stopped'}`, 'success');
                await this.loadCameras();
            } else {
                this.showToast(result.error || 'Failed to toggle stream', 'error');
            }
        } catch (error) {
            this.showToast('Error toggling stream', 'error');
        }
    }

    async toggleRecording(cameraId, start) {
        try {
            const endpoint = start ? 'start-recording' : 'stop-recording';
            const response = await fetch(`/api/cameras/${cameraId}/${endpoint}`, { method: 'POST' });
            const result = await response.json();
            if (result.success) {
                this.showToast(`Recording ${start ? 'started' : 'stopped'}`, 'success');
                await this.loadCameras();
            } else {
                this.showToast(result.error || 'Failed to toggle recording', 'error');
            }
        } catch (error) {
            this.showToast('Error toggling recording', 'error');
        }
    }

    async deleteCamera(cameraId) {
        if (!confirm('Are you sure you want to delete this camera?')) return;

        try {
            const response = await fetch(`/api/cameras/${cameraId}`, { method: 'DELETE' });
            const result = await response.json();

            if (result.success) {
                this.showToast('Camera deleted successfully', 'success');
                await this.loadCameras();
            } else {
                this.showToast('Failed to delete camera', 'error');
            }
        } catch (error) {
            console.error('Error deleting camera:', error);
            this.showToast('Error deleting camera', 'error');
        }
    }

    async showAddCameraModal() {
        document.getElementById('add-camera-modal').classList.add('active');
    }

    hideAddCameraModal() {
        document.getElementById('add-camera-modal').classList.remove('active');
        document.getElementById('add-camera-form').reset();
        document.getElementById('submit-add-btn').disabled = true;
        document.getElementById('validation-result').style.display = 'none';
    }

    async validateCameraUrl() {
        const rtspUrl = document.getElementById('rtsp-url').value;
        const resultDiv = document.getElementById('validation-result');
        const validateBtn = document.getElementById('validate-btn');
        const submitBtn = document.getElementById('submit-add-btn');

        if (!rtspUrl) {
            this.showToast('Please enter an RTSP URL', 'warning');
            return;
        }

        validateBtn.disabled = true;
        validateBtn.textContent = 'Checking...';
        resultDiv.style.display = 'block';
        resultDiv.innerHTML = 'Connecting to camera, please wait...';
        resultDiv.style.color = 'var(--text-secondary)';

        try {
            const response = await fetch('/api/validate-camera', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ rtsp_url: rtspUrl })
            });
            const data = await response.json();

            if (data.success) {
                const caps = data.capabilities;
                resultDiv.innerHTML = `
                    <div style="color: var(--success-color); margin-bottom: 8px;"><strong>✓ Connection Successful</strong></div>
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; font-size: 0.85rem;">
                        <div>Resolution: <span style="color: var(--text-primary);">${caps.resolution}</span></div>
                        <div>FPS: <span style="color: var(--text-primary);">${caps.fps}</span></div>
                        <div style="grid-column: 1 / -1;">Codec: <span style="color: var(--text-primary);">${caps.codec}</span></div>
                    </div>
                `;
                submitBtn.disabled = false;
            } else {
                resultDiv.innerHTML = `
                    <div style="color: var(--danger-color);"><strong>✗ Validation Failed</strong></div>
                    <div style="margin-top: 4px; font-size: 0.85rem;">${data.error}</div>
                `;
                submitBtn.disabled = true;
            }
        } catch (error) {
            resultDiv.innerHTML = `<div style="color: var(--danger-color);">Error checking camera: ${error.message}</div>`;
            submitBtn.disabled = true;
        } finally {
            validateBtn.disabled = false;
            validateBtn.textContent = 'Validate';
        }
    }

    async addCamera() {
        const name = document.getElementById('camera-name').value;
        const type = document.getElementById('camera-type').value;
        const rtspUrl = document.getElementById('rtsp-url').value;
        const submitBtn = document.getElementById('submit-add-btn');

        if (!name || !rtspUrl) {
            this.showToast('Please fill in all required fields', 'warning');
            return;
        }

        const originalText = submitBtn.textContent;
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="connection-spinner" style="width: 16px; height: 16px; display: inline-block; border-width: 2px; vertical-align: middle; margin-right: 8px;"></span>Adding...';

        try {
            // this.showToast('Adding camera...', 'info'); // Toast is redundant if button shows loading
            const response = await fetch('/api/cameras', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    name: name,
                    type: type,
                    rtsp_url: rtspUrl
                })
            });

            const result = await response.json();

            if (result.success) {
                this.showToast('Camera added successfully', 'success');
                this.hideAddCameraModal();
                await this.loadCameras();
            } else {
                this.showToast('Failed to add camera: ' + result.error, 'error');
                submitBtn.disabled = false;
                submitBtn.textContent = originalText;
            }
        } catch (error) {
            console.error('Error adding camera:', error);
            this.showToast('Error adding camera', 'error');
            submitBtn.disabled = false;
            submitBtn.textContent = originalText;
        }
    }

    async startRecording(cameraId, rtspUrl) {
        try {
            const response = await fetch(`/api/cameras/${cameraId}/start-recording`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            });

            const result = await response.json();
            if (result.success) {
                this.showToast('Recording started', 'success');
                await this.loadCameras();
            } else {
                this.showToast('Failed to start recording: ' + result.error, 'error');
            }
        } catch (error) {
            console.error('Error starting recording:', error);
            this.showToast('Error starting recording', 'error');
        }
    }

    updateCameraFrame(cameraId, frameData) {
        // Update live preview frames
        const cameraEl = document.querySelector(`[data-camera-id="${cameraId}"] .camera-feed`);
        if (cameraEl && frameData) {
            cameraEl.style.backgroundImage = `url(${frameData})`;
        }
    }

    async updateSystemStatus() {
        const activeCameras = this.cameras.filter(c => c.streaming || c.recording).length;
        document.getElementById('active-cameras').textContent = activeCameras;

        // You could add actual storage monitoring here
        document.getElementById('storage-status').textContent = 'OK';
    }

    showToast(message, type = 'info') {
        // Create toast element
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.textContent = message;

        // Add to body
        document.body.appendChild(toast);

        // Trigger animation
        setTimeout(() => toast.classList.add('show'), 10);

        // Remove after 3 seconds
        setTimeout(() => {
            toast.classList.remove('show');
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }

    playAudioForCamera(cameraId) {
        const audioElement = document.getElementById('camera-audio');
        if (!audioElement) return;

        // Create audio stream URL from the video stream
        // The /stream/ endpoint returns MJPEG with audio
        audioElement.src = `/stream/${cameraId}`;
        audioElement.volume = 0.3; // Set lower volume for preview

        // Try to play - note: some browsers may require user interaction first
        const playPromise = audioElement.play();
        if (playPromise !== undefined) {
            playPromise.catch(() => {
                // Audio autoplay might be blocked by browser
                console.debug('Audio autoplay blocked or unavailable');
            });
        }
    }

    stopAudioForCamera() {
        const audioElement = document.getElementById('camera-audio');
        if (!audioElement) return;

        audioElement.pause();
        audioElement.currentTime = 0;
    }
}

// Initialize app when DOM is ready
let app;
document.addEventListener('DOMContentLoaded', () => {
    app = new NVRApp();
});
