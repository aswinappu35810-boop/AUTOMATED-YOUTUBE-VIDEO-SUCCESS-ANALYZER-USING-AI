// static/script.js - FIXED VERSION WITH DEBUGGING
document.addEventListener('DOMContentLoaded', function() {
    const uploadForm = document.getElementById('uploadForm');
    const analyzeBtn = document.querySelector('button[type="submit"]');
    const loadingDiv = document.getElementById('loading');
    const progressFill = document.getElementById('progressFill');
    
    console.log('Script loaded, form:', uploadForm);
    
    if (uploadForm) {
        uploadForm.addEventListener('submit', async function(e) {
            e.preventDefault();
            console.log('Form submitted!');
            
            // Show loading
            if (analyzeBtn) {
                analyzeBtn.textContent = 'Analyzing...';
                analyzeBtn.disabled = true;
            }
            if (loadingDiv) {
                loadingDiv.style.display = 'block';
            }
            
            // Animate progress bar
            let progress = 0;
            const progressInterval = setInterval(() => {
                progress += 5;
                if (progress > 90) progress = 90;
                if (progressFill) {
                    progressFill.style.width = progress + '%';
                }
            }, 500);
            
            const formData = new FormData(this);
            
            try {
                // Get CSRF token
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
                
                const csrftoken = getCookie('csrftoken');
                
                console.log('Sending request to /upload/');
                const response = await fetch('/upload/', {
                    method: 'POST',
                    body: formData,
                    headers: {
                        'X-CSRFToken': csrftoken
                    }
                });
                
                clearInterval(progressInterval);
                if (progressFill) {
                    progressFill.style.width = '100%';
                }
                
                const data = await response.json();
                console.log('=== RESPONSE DATA ===');
                console.log('Full response:', data);
                console.log('Success:', data.success);
                console.log('Success rate:', data.success_rate);
                console.log('Hook score:', data.hook);
                console.log('Presentation score:', data.presentation);
                console.log('Visual edits score:', data.visual_edits);
                console.log('Content score:', data.content);
                console.log('Relevance score:', data.relevance);
                console.log('Results JSON:', data.results_json);
                if (data.results_json) {
                    console.log('Feedback object:', data.results_json.feedback);
                }
                console.log('===================');
                
                // Hide loading indicator
                if (loadingDiv) {
                    loadingDiv.style.display = 'none';
                }
                if (analyzeBtn) {
                    analyzeBtn.textContent = 'Analyze Video';
                    analyzeBtn.disabled = false;
                }
                
                if (data.success) {
                    displayResults(data);
                    showRecommendations(data);
                } else {
                    alert('Error: ' + (data.error || 'Unknown error'));
                }
            } catch (err) {
                console.error('Network error:', err);
                clearInterval(progressInterval);
                if (loadingDiv) {
                    loadingDiv.style.display = 'none';
                }
                if (analyzeBtn) {
                    analyzeBtn.textContent = 'Analyze Video';
                    analyzeBtn.disabled = false;
                }
                alert('Network Error: ' + err.message);
            }
        });
    }
    
    function getScoreClass(score) {
        if (score >= 70) return 'score-good';
        if (score >= 40) return 'score-average';
        return 'score-poor';
    }
    
    function getScoreColor(score) {
        if (score >= 70) return '#4CAF50';
        if (score >= 40) return '#FF9800';
        return '#F44336';
    }
    
    function displayResults(data) {
        console.log('=== DISPLAY RESULTS CALLED ===');
        console.log('Data received:', data);
        
        // Update overall success rate
        const successRateElement = document.getElementById('successRate');
        const successRateDisplay = document.getElementById('successRateDisplay');
        console.log('Success rate element:', successRateElement);
        console.log('Success rate display:', successRateDisplay);
        
        if (successRateElement && data.success_rate != null) {
            const rate = parseFloat(data.success_rate);
            successRateElement.textContent = rate.toFixed(1);
            console.log('Set success rate to:', rate.toFixed(1));
            if (successRateDisplay) {
                successRateDisplay.className = 'success-rate-display ' + getScoreClass(rate);
            }
        }
        
        // Update scores table
        const tbody = document.querySelector('#scoresTable tbody');
        console.log('Table tbody element:', tbody);
        
        if (!tbody) {
            console.error('ERROR: Could not find table tbody!');
            return;
        }
        
        // Extract scores with extensive logging
        const hookScore = parseFloat(data.hook) || 0;
        const presentationScore = parseFloat(data.presentation) || 0;
        const visualEditsScore = parseFloat(data.visual_edits) || 0;
        const contentScore = parseFloat(data.content) || 0;
        const relevanceScore = parseFloat(data.relevance) || 0;
        
        console.log('Extracted scores:', {
            hook: hookScore,
            presentation: presentationScore,
            visual_edits: visualEditsScore,
            content: contentScore,
            relevance: relevanceScore
        });
        
        // Extract feedback - prioritize actual backend data
        let feedback = {};
        
        // Check if results_json exists and has feedback
        if (data.results_json && data.results_json.feedback) {
            feedback = data.results_json.feedback;
            console.log('Using backend feedback:', feedback);
        } else {
            console.log('No backend feedback found, generating from scores');
            // Generate feedback based on scores if not provided
            feedback = {
                hook: hookScore > 70 ? 'Strong opening that grabs attention!' : hookScore > 50 ? 'Good engagement, could be stronger' : 'Needs better hook to capture viewers',
                presentation: presentationScore > 70 ? 'Excellent delivery and pacing!' : presentationScore > 50 ? 'Smooth delivery overall' : 'Work on clarity and pacing',
                visual_edits: visualEditsScore > 70 ? 'Dynamic editing keeps viewers engaged!' : visualEditsScore > 50 ? 'Good visual variety' : 'Add more cuts and transitions',
                content: contentScore > 70 ? 'Highly relevant and valuable content!' : contentScore > 50 ? 'Relevant topics covered' : 'Improve content structure and relevance',
                relevance: relevanceScore > 70 ? 'Perfectly aligned with current trends!' : relevanceScore > 50 ? 'Trend-aligned content' : 'Consider incorporating trending topics'
            };
            console.log('Generated feedback:', feedback);
        }
        
        const aspects = [
            { name: 'Hook', score: hookScore, feedback: feedback.hook || 'Analysis complete' },
            { name: 'Presentation', score: presentationScore, feedback: feedback.presentation || 'Analysis complete' },
            { name: 'Visual Edits', score: visualEditsScore, feedback: feedback.visual_edits || 'Analysis complete' },
            { name: 'Content', score: contentScore, feedback: feedback.content || 'Analysis complete' },
            { name: 'Relevance', score: relevanceScore, feedback: feedback.relevance || 'Analysis complete' }
        ];
        
        console.log('Aspects array:', aspects);
        console.log('Number of aspects:', aspects.length);
        
        // Clear existing rows
        tbody.innerHTML = '';
        console.log('Cleared tbody, now adding rows...');
        
        // Add each aspect row
        aspects.forEach((aspect, index) => {
            console.log(`Creating row ${index} for ${aspect.name}:`, aspect);
            const row = document.createElement('tr');
            const score = Math.min(100, Math.max(0, aspect.score));
            row.innerHTML = `
                <td>${aspect.name}</td>
                <td class="${getScoreClass(score)}">${score.toFixed(1)}</td>
                <td>${aspect.feedback}</td>
                <td>
                    <div class="progress-bar">
                        <div class="progress-fill" style="width: ${score}%; background-color: ${getScoreColor(score)};"></div>
                    </div>
                </td>
            `;
            tbody.appendChild(row);
            console.log(`Row ${index} added`);
        });
        
        console.log('All rows added. Final tbody.children.length:', tbody.children.length);
        
        // Show results section
        const resultsDiv = document.getElementById('results');
        console.log('Results div:', resultsDiv);
        if (resultsDiv) {
            resultsDiv.style.display = 'block';
            console.log('Results section displayed');
            resultsDiv.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
        
        console.log('=== DISPLAY RESULTS COMPLETE ===');
    }
    
    function showRecommendations(data) {
        console.log('=== SHOW RECOMMENDATIONS CALLED ===');
        const recommendations = [];
        
        const hookScore = parseFloat(data.hook) || 0;
        const presentationScore = parseFloat(data.presentation) || 0;
        const visualEditsScore = parseFloat(data.visual_edits) || 0;
        const contentScore = parseFloat(data.content) || 0;
        const relevanceScore = parseFloat(data.relevance) || 0;
        const successRate = parseFloat(data.success_rate) || 0;
        
        if (hookScore < 70) {
            if (hookScore < 40) {
                recommendations.push('🚨 <strong>Critical:</strong> Your video hook needs major improvement. Start with a compelling question or surprising fact in the first 10 seconds.');
            } else {
                recommendations.push('⚠️ <strong>Hook:</strong> Consider starting with a stronger opening question or statement to grab attention faster.');
            }
        }
        
        if (presentationScore < 70) {
            if (presentationScore < 40) {
                recommendations.push('🚨 <strong>Critical:</strong> Work on your speaking clarity and pacing. Practice with a script and use pauses effectively.');
            } else {
                recommendations.push('⚠️ <strong>Presentation:</strong> Try to speak more clearly and maintain a consistent pace throughout the video.');
            }
        }
        
        if (visualEditsScore < 70) {
            if (visualEditsScore < 40) {
                recommendations.push('🚨 <strong>Critical:</strong> Your video needs more visual variety. Add cuts, transitions, and on-screen text to maintain viewer interest.');
            } else {
                recommendations.push('⚠️ <strong>Visual Edits:</strong> Consider adding more scene cuts or B-roll footage to keep the video dynamic.');
            }
        }
        
        if (contentScore < 70) {
            if (contentScore < 40) {
                recommendations.push('🚨 <strong>Critical:</strong> Content needs better structure. Ensure your video has a clear beginning, middle, and end with key takeaways.');
            } else {
                recommendations.push('⚠️ <strong>Content:</strong> Research trending topics in your niche and structure your content with clear sections.');
            }
        }
        
        if (relevanceScore < 70) {
            if (relevanceScore < 40) {
                recommendations.push('🚨 <strong>Critical:</strong> Consider current trends and topics. Use relevant hashtags and references to increase discoverability.');
            } else {
                recommendations.push('⚠️ <strong>Relevance:</strong> Include more current references or trending visual elements to increase relevance.');
            }
        }
        
        // Positive feedback
        if (hookScore >= 80) recommendations.push('✅ <strong>Excellent Hook:</strong> Your opening effectively grabs attention!');
        if (presentationScore >= 80) recommendations.push('✅ <strong>Great Presentation:</strong> Your delivery is clear and engaging!');
        if (visualEditsScore >= 80) recommendations.push('✅ <strong>Strong Visuals:</strong> Your editing keeps the video dynamic and interesting!');
        if (contentScore >= 80) recommendations.push('✅ <strong>Great Content:</strong> Your topics are relevant and well-structured!');
        if (relevanceScore >= 80) recommendations.push('✅ <strong>Excellent Relevance:</strong> Your video aligns well with current trends!');
        
        const recommendationsList = document.getElementById('recommendationsList');
        console.log('Recommendations list element:', recommendationsList);
        console.log('Number of recommendations:', recommendations.length);
        
        if (recommendationsList) {
            recommendationsList.innerHTML = '';
            
            if (recommendations.length === 0) {
                const li = document.createElement('li');
                li.innerHTML = '🎉 <strong>Excellent!</strong> Your video has great metrics across all aspects. Keep up the good work!';
                recommendationsList.appendChild(li);
            } else {
                recommendations.forEach(rec => {
                    const li = document.createElement('li');
                    li.innerHTML = rec;
                    recommendationsList.appendChild(li);
                });
                
                const overallAssessment = document.createElement('li');
                overallAssessment.style.marginTop = '10px';
                overallAssessment.style.fontWeight = 'bold';
                overallAssessment.style.paddingTop = '10px';
                overallAssessment.style.borderTop = '1px solid #ddd';
                
                if (successRate >= 80) {
                    overallAssessment.innerHTML = '🏆 <strong>Overall:</strong> This video has high success potential!';
                } else if (successRate >= 60) {
                    overallAssessment.innerHTML = '📈 <strong>Overall:</strong> Good foundation, with room for improvement in some areas.';
                } else if (successRate >= 40) {
                    overallAssessment.innerHTML = '📊 <strong>Overall:</strong> Consider implementing the recommendations above to improve success rate.';
                } else {
                    overallAssessment.innerHTML = '🎯 <strong>Overall:</strong> Focus on the critical recommendations to significantly improve your video.';
                }
                recommendationsList.appendChild(overallAssessment);
            }
            console.log('Recommendations populated');
        }
        
        console.log('=== SHOW RECOMMENDATIONS COMPLETE ===');
    }
});