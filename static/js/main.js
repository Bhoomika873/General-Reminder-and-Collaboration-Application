// Global Alarm Interval Variable
let alarmRepeater = null;

// Modal Functions
function openModal(modalId) {
    document.getElementById(modalId).classList.add('active');
}

function closeModal(modalId) {
    document.getElementById(modalId).classList.remove('active');
    if (modalId === 'alarmModal') {
        stopAlarm();
    }
}

// Close modal when clicking outside
window.onclick = function (event) {
    if (event.target.classList.contains('modal')) {
        event.target.classList.remove('active');
        if (event.target.id === 'alarmModal') {
            stopAlarm();
        }
    }
}

function startAlarm() {
    // Play immediately
    playBeep();
    // Loop every 1 second
    if (!alarmRepeater) {
        alarmRepeater = setInterval(playBeep, 1000);
    }
}

function stopAlarm() {
    if (alarmRepeater) {
        clearInterval(alarmRepeater);
        alarmRepeater = null;
    }
}

// Set Current Date
document.addEventListener('DOMContentLoaded', function () {
    const dateSpan = document.getElementById('currentDate');
    if (dateSpan) {
        const options = { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' };
        dateSpan.innerText = new Date().toLocaleDateString(undefined, options);
    }

    // Notification Permission Request
    // if ("Notification" in window) {
    //    if (Notification.permission !== "granted" && Notification.permission !== "denied") {
    //        Notification.requestPermission();
    //    }
    // }

    // Start checking for reminders
    setInterval(checkReminders, 5000); // Check every 5 seconds
});

// Map Logic
let map, marker;

function toggleMap() {
    const container = document.getElementById('mapContainer');
    if (container.style.display === 'none') {
        container.style.display = 'block';
        if (!map) {
            map = L.map('mapContainer').setView([51.505, -0.09], 13); // Default (London) or user pos
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '© OpenStreetMap contributors'
            }).addTo(map);

            // Try to get user location
            if (navigator.geolocation) {
                navigator.geolocation.getCurrentPosition(pos => {
                    const { latitude, longitude } = pos.coords;
                    map.setView([latitude, longitude], 13);
                });
            }

            map.on('click', function (e) {
                const { lat, lng } = e.latlng;
                if (marker) map.removeLayer(marker);
                marker = L.marker([lat, lng]).addTo(map);
                document.getElementById('latInput').value = lat;
                document.getElementById('lngInput').value = lng;
                document.getElementById('locationText').innerText = `Selected: ${lat.toFixed(4)}, ${lng.toFixed(4)}`;
            });
        }
        setTimeout(() => map.invalidateSize(), 100); // Fix map render issue
    } else {
        container.style.display = 'none';
    }
}

const notifiedReminders = new Set();

function checkReminders() {
    fetch('/api/reminders')
        .then(response => {
            if (response.ok) return response.json();
            throw new Error('Network response was not ok');
        })
        .then(reminders => {
            const now = new Date();

            // Get User Location for Proximity Check
            if (navigator.geolocation) {
                navigator.geolocation.getCurrentPosition(position => {
                    const userLat = position.coords.latitude;
                    const userLng = position.coords.longitude;
                    checkProximity(reminders, userLat, userLng);
                }, error => {
                    // console.log("Geo error or permission denied");
                });
            }

            reminders.forEach(reminder => {
                const reminderTime = new Date(reminder.date_time);
                // Check if reminder is due (within last 60 seconds)
                const timeDiff = now - reminderTime;

                // Time-based check
                if (timeDiff >= 0 && timeDiff < 60000) {
                    if (!notifiedReminders.has(reminder.id)) {
                        showInAppNotification(reminder.title, reminder.group);
                        notifiedReminders.add(reminder.id);
                    }
                }
            });
        })
        .catch(error => console.error('Error fetching reminders:', error));
}

function checkProximity(reminders, userLat, userLng) {
    reminders.forEach(reminder => {
        if (reminder.latitude && reminder.longitude) {
            const dist = getDistanceFromLatLonInKm(userLat, userLng, reminder.latitude, reminder.longitude);
            // Threshold: 0.2 km (200 meters)
            if (dist < 0.2) {
                if (!notifiedReminders.has('loc_' + reminder.id)) {
                    showInAppNotification(`📍 Near Location: ${reminder.title}`, reminder.group);
                    notifiedReminders.add('loc_' + reminder.id); // different key for loc reminders
                }
            }
        }
    });
}

// Haversine Formula
function getDistanceFromLatLonInKm(lat1, lon1, lat2, lon2) {
    var R = 6371; // Radius of the earth in km
    var dLat = deg2rad(lat2 - lat1);  // deg2rad below
    var dLon = deg2rad(lon2 - lon1);
    var a =
        Math.sin(dLat / 2) * Math.sin(dLat / 2) +
        Math.cos(deg2rad(lat1)) * Math.cos(deg2rad(lat2)) *
        Math.sin(dLon / 2) * Math.sin(dLon / 2)
        ;
    var c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    var d = R * c; // Distance in km
    return d;
}

function deg2rad(deg) {
    return deg * (Math.PI / 180)
}

function showInAppNotification(title, group) {
    const modal = document.getElementById('alarmModal');
    const titleEl = document.getElementById('alarmTitle');
    const groupEl = document.getElementById('alarmGroup');

    if (modal && titleEl && groupEl) {
        titleEl.textContent = title;
        groupEl.textContent = group === 'Personal' ? 'Personal Reminder' : `Group: ${group}`;
        openModal('alarmModal');

        startAlarm();
        // Optional: Play sound if you have an audio file, for now just visual
        // const audio = new Audio('/static/alarm.mp3');
        // audio.play().catch(e => console.log('Audio play failed', e));
    }
}

function playBeep() {
    try {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (!AudioContext) return;

        const ctx = new AudioContext();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();

        osc.connect(gain);
        gain.connect(ctx.destination);

        osc.type = 'sine';
        osc.frequency.setValueAtTime(880, ctx.currentTime); // A5
        gain.gain.setValueAtTime(0.1, ctx.currentTime);

        osc.start();
        gain.gain.exponentialRampToValueAtTime(0.00001, ctx.currentTime + 0.5);
        osc.stop(ctx.currentTime + 0.5);
    } catch (e) {
        console.error("Audio play failed", e);
    }
}
