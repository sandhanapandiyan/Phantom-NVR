# NVR System - Custom Settings & Configuration

## ✅ **New Settings Feature**

You can now fully customize the NVR system directly from the web interface!

### 🔧 **Customizable Options:**

#### **1. Segment Duration** ⏱️
Control how long each video file is.
- **5 Minutes** (300s)
- **10 Minutes** (600s) - *Default*
- **15 Minutes** (900s)
- **30 Minutes** (1800s)
- **60 Minutes** (3600s)

*Why change this?*
- Shorter segments = Safer (less data lost if power cuts)
- Longer segments = Fewer files to manage

#### **2. Retention Period** 📅
Control how long recordings are kept before auto-deletion.
- **Range:** 1 to 365 days
- **Default:** 7 days

*Why change this?*
- Longer retention = More storage space needed
- Shorter retention = Saves disk space

#### **3. Recording Format** 🎥
Choose the container format for your video files.
- **MP4** (Recommended) - Best compatibility
- **MKV** (Matroska) - Robust against corruption
- **MOV** (QuickTime) - Good for Apple devices
- **AVI** - Legacy support
- **TS** (MPEG-TS) - Best for streaming, recoverable if crash occurs

#### **4. Video Codec** 🎞️
Control how video is processed.
- **Copy (Direct Stream)** - *Recommended*
  - Uses almost ZERO CPU
  - Exact quality as camera
  - Best for Raspberry Pi / Low-power devices
- **H.264 (Re-encode)**
  - High CPU usage
  - Useful if original stream is incompatible

#### **5. Audio Codec** 🔊
Control audio recording settings.
- **AAC** - *Recommended* (Best quality/size balance)
- **MP3** - Universal compatibility
- **Copy** - Original audio from camera
- **No Audio** - Video only (saves space)

---

## 🚀 **How to Use:**

1. Go to the new **Settings** tab in the sidebar
2. Adjust your preferences
3. Click **"Save Settings"**
4. Changes apply immediately to **new** recordings!

---

## ⚙️ **Technical Implementation:**

- **Config File:** `config/settings.json`
- **Dynamic Updates:** Recording threads pick up changes automatically for the *next* segment.
- **Persistence:** Settings survive server restarts.
- **Validation:** Prevents invalid values (e.g., negative duration).

---

## 📊 **Optimized for Raspberry Pi 3B+**

The defaults are tuned for performance:
- **Codec:** `copy` (Direct stream copy)
- **Format:** `mp4` (with +faststart for web playback)
- **Audio:** `aac` (Low overhead)

**Recommended Usage:**
Keep "Video Codec" set to **Copy** for best performance on the Pi. Re-encoding (H.264) might overload the CPU if you have multiple cameras.

---

## 🎉 **Result:**

Your NVR is now fully customizable!
- ✅ **Flexible:** Choose what works for your storage
- ✅ **Compatible:** Support for various players
- **User-Friendly:** No editing config files manually
- **Professional:** Complete control over your surveillance data

**Refresh your browser to see the new Settings tab!** 🎊
