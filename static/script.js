document.getElementById('uploadForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const formData = new FormData();
    const videoFile = document.querySelector('input[name="video"]').files[0];
    formData.append('video', videoFile);
    
    try {
        const response = await fetch('/upload/', {
            method: 'POST',
            body: formData,
            headers: {
                'X-CSRFToken': getCookie('csrftoken')
            }
        });
        
        const data = await response.json();
        
        if (data.success) {
            displayResults(data);
        } else {
            alert('Error: ' + data.error);
        }
    } catch (error) {
        alert('Upload failed: ' + error.message);
    }
});

function displayResults(data) {
    document.getElementById('successRate').textContent = data.success_rate || 0;
    
    const tbody = document.querySelector('#scoresTable tbody');
    tbody.innerHTML = '';
    
    if (data.scores) {
        Object.entries(data.scores).forEach(([aspect, score]) => {
            const row = tbody.insertRow();
            row.innerHTML = `
                <td>${aspect}</td>
                <td>${score.score}</td>
                <td>${score.feedback}</td>
            `;
        });
    }
    
    document.getElementById('results').style.display = 'block';
}

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}
