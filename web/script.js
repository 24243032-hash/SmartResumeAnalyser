/* =========================================================================
   Smart Resume Analyzer — vanilla JS frontend logic.
   No frameworks, no external libraries. Talks to the stdlib Python
   server over fetch(); the bulk endpoint streams newline-delimited JSON
   progress events, everything else is a normal JSON round trip.
   ========================================================================= */

(function(){

  /* ---------------------------------------------------------- state ---- */
  const state = {
    bulk: { jdMode: "upload", jdFile: null, jdText: "", resumes: [] }, // resumes: [{id, file}]
    individual: { jdMode: "upload", jdFile: null, jdText: "", resumeFile: null },
    lastBulkResult: null,   // {candidates, stats}
    lastIndividualResult: null,
  };
  let resumeIdCounter = 0;

  /* ---------------------------------------------------------- utils ---- */
  function $(id){ return document.getElementById(id); }
  function qs(sel, root){ return (root||document).querySelector(sel); }
  function qsa(sel, root){ return Array.from((root||document).querySelectorAll(sel)); }

  function showToast(message, kind){
    const t = $("toast");
    t.textContent = message;
    t.className = "toast" + (kind ? " " + kind : "");
    t.hidden = false;
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(()=>{ t.hidden = true; }, 3800);
  }

  function scoreColor(score){
    if(score >= 75) return "green";
    if(score >= 60) return "amber";
    return "red";
  }
  function badgeClassForRecommendation(rec){
    if(rec === "Highly Recommended") return "green";
    if(rec === "Strong Candidate") return "blue";
    if(rec === "Consider") return "amber";
    return "red";
  }

  /* ---------------------------------------------------------- navigation */
  function goToScreen(id){
    qsa(".screen").forEach(s => s.classList.remove("active"));
    $(id).classList.add("active");
    qsa(".side-link").forEach(b => b.classList.toggle("active", b.dataset.target === id));
    window.scrollTo({top:0, behavior:"smooth"});
  }

  qsa(".side-link").forEach(btn=>{
    btn.addEventListener("click", ()=> goToScreen(btn.dataset.target));
  });
  $("chooseBulk").addEventListener("click", ()=> goToScreen("screen-bulk"));
  $("chooseIndividual").addEventListener("click", ()=> goToScreen("screen-individual"));

  /* ---------------------------------------------------------- JD tabs (shared pattern) */
  function wireJdTabs(scope, uploadBoxId, pasteBoxId, modeStateSetter){
    qsa(".jd-tab", scope).forEach(tab=>{
      tab.addEventListener("click", ()=>{
        qsa(".jd-tab", scope).forEach(t=>t.classList.remove("active"));
        tab.classList.add("active");
        const mode = tab.dataset.jdmode;
        $(uploadBoxId).hidden = mode !== "upload";
        $(pasteBoxId).hidden = mode !== "paste";
        modeStateSetter(mode);
      });
    });
  }
  wireJdTabs(qs("#screen-bulk .panel-grid .card:first-child"), "bulkJdUpload", "bulkJdPaste", m => state.bulk.jdMode = m);
  wireJdTabs(qs("#screen-individual .panel-grid .card:nth-child(2)"), "indJdUpload", "indJdPaste", m => state.individual.jdMode = m);

  $("bulkJdText").addEventListener("input", e => state.bulk.jdText = e.target.value);
  $("indJdText").addEventListener("input", e => state.individual.jdText = e.target.value);

  /* ---------------------------------------------------------- generic dropzone wiring */
  function wireDropzone(dropzoneEl, browseBtn, inputEl, onFiles){
    browseBtn.addEventListener("click", ()=> inputEl.click());
    inputEl.addEventListener("change", ()=> { onFiles(Array.from(inputEl.files)); inputEl.value = ""; });
    ["dragenter","dragover"].forEach(evt=>{
      dropzoneEl.addEventListener(evt, e=>{ e.preventDefault(); dropzoneEl.classList.add("dragover"); });
    });
    ["dragleave","drop"].forEach(evt=>{
      dropzoneEl.addEventListener(evt, e=>{ e.preventDefault(); dropzoneEl.classList.remove("dragover"); });
    });
    dropzoneEl.addEventListener("drop", e=>{
      const files = Array.from(e.dataTransfer.files || []);
      if(files.length) onFiles(files);
    });
  }

  /* ---------------------------------------------------------- Bulk: JD single file */
  wireDropzone($("bulkJdDropzone"), $("bulkJdBrowseBtn"), $("bulkJdFile"), files=>{
    if(!files.length) return;
    setBulkJdFile(files[0]);
  });
  function setBulkJdFile(file){
    state.bulk.jdFile = file;
    const chip = $("bulkJdChip");
    chip.hidden = false;
    chip.innerHTML = `<span>${escapeHtml(file.name)}</span>`;
    const removeBtn = document.createElement("button");
    removeBtn.textContent = "✕";
    removeBtn.addEventListener("click", ()=>{ state.bulk.jdFile = null; chip.hidden = true; });
    chip.appendChild(removeBtn);
  }

  /* ---------------------------------------------------------- Individual: JD single file */
  wireDropzone($("indJdDropzone"), $("indJdBrowseBtn"), $("indJdFile"), files=>{
    if(!files.length) return;
    setIndJdFile(files[0]);
  });
  function setIndJdFile(file){
    state.individual.jdFile = file;
    const chip = $("indJdChip");
    chip.hidden = false;
    chip.innerHTML = `<span>${escapeHtml(file.name)}</span>`;
    const removeBtn = document.createElement("button");
    removeBtn.textContent = "✕";
    removeBtn.addEventListener("click", ()=>{ state.individual.jdFile = null; chip.hidden = true; });
    chip.appendChild(removeBtn);
  }

  /* ---------------------------------------------------------- Individual: resume single file */
  wireDropzone($("indResumeDropzone"), $("indResumeBrowseBtn"), $("indResumeFile"), files=>{
    if(!files.length) return;
    setIndResumeFile(files[0]);
  });
  function setIndResumeFile(file){
    state.individual.resumeFile = file;
    const chip = $("indResumeChip");
    chip.hidden = false;
    chip.innerHTML = `<span>${escapeHtml(file.name)}</span>`;
    const removeBtn = document.createElement("button");
    removeBtn.textContent = "✕";
    removeBtn.addEventListener("click", ()=>{ state.individual.resumeFile = null; chip.hidden = true; });
    chip.appendChild(removeBtn);
  }

  /* ---------------------------------------------------------- Bulk: multi resumes */
  wireDropzone($("bulkResumeDropzone"), $("bulkResumeBrowseBtn"), $("bulkResumeFiles"), files=>{
    addBulkResumes(files);
  });
  $("bulkAddMoreBtn").addEventListener("click", ()=> $("bulkResumeFiles").click());
  $("bulkClearAllBtn").addEventListener("click", ()=>{
    state.bulk.resumes = [];
    renderBulkResumeList();
  });

  function addBulkResumes(files){
    const existingNames = new Set(state.bulk.resumes.map(r => r.file.name));
    let duplicateCount = 0;
    files.forEach(file=>{
      if(existingNames.has(file.name)){ duplicateCount++; }
      state.bulk.resumes.push({ id: ++resumeIdCounter, file });
      existingNames.add(file.name);
    });
    if(duplicateCount > 0){
      showToast(`${duplicateCount} file(s) had a duplicate name — both were kept and will be labeled separately.`, "");
    }
    renderBulkResumeList();
  }

  function renderBulkResumeList(){
    $("bulkResumeCount").textContent = `Selected resumes: ${state.bulk.resumes.length}`;
    const list = $("bulkResumeList");
    list.innerHTML = "";
    if(state.bulk.resumes.length === 0){
      const li = document.createElement("li");
      li.className = "empty-hint";
      li.textContent = "No resumes uploaded yet.";
      li.style.background = "none"; li.style.border = "none";
      list.appendChild(li);
      return;
    }
    state.bulk.resumes.forEach(entry=>{
      const li = document.createElement("li");
      const span = document.createElement("span");
      span.className = "fname";
      span.textContent = entry.file.name;
      const btn = document.createElement("button");
      btn.textContent = "✕";
      btn.addEventListener("click", ()=>{
        state.bulk.resumes = state.bulk.resumes.filter(r => r.id !== entry.id);
        renderBulkResumeList();
      });
      li.appendChild(span);
      li.appendChild(btn);
      list.appendChild(li);
    });
  }
  renderBulkResumeList();

  function escapeHtml(str){
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  /* ============================================================
     BULK ANALYSIS — submit, stream progress, render results
     ============================================================ */

  $("bulkAnalyzeBtn").addEventListener("click", runBulkAnalysis);

  async function runBulkAnalysis(){
    $("bulkFormError").textContent = "";

    if(state.bulk.jdMode === "upload" && !state.bulk.jdFile){
      $("bulkFormError").textContent = "Please upload a Job Description before analysis.";
      return;
    }
    if(state.bulk.jdMode === "paste" && !$("bulkJdText").value.trim()){
      $("bulkFormError").textContent = "Please upload a Job Description before analysis.";
      return;
    }
    if(state.bulk.resumes.length === 0){
      $("bulkFormError").textContent = "No resumes uploaded yet. Please upload at least one resume.";
      return;
    }

    const form = new FormData();
    if(state.bulk.jdMode === "upload"){
      form.append("jd_file", state.bulk.jdFile, state.bulk.jdFile.name);
    } else {
      form.append("jd_text", $("bulkJdText").value.trim());
    }
    state.bulk.resumes.forEach(entry => form.append("resumes", entry.file, entry.file.name));
    form.append("required_years", $("bulkRequiredYears").value);

    $("bulkAnalyzeBtn").disabled = true;
    $("bulkResults").hidden = true;
    $("bulkProgressBox").hidden = false;
    $("bulkProgressFill").style.width = "0%";
    $("bulkProgressText").textContent = "Starting analysis…";

    try{
      const response = await fetch("/analyze-bulk", { method: "POST", body: form });
      if(!response.ok){
        const err = await response.json().catch(()=>({error:"Analysis failed."}));
        throw new Error(err.error || "Analysis failed.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finalPayload = null;

      while(true){
        const { done, value } = await reader.read();
        if(done) break;
        buffer += decoder.decode(value, { stream:true });
        let lines = buffer.split("\n");
        buffer = lines.pop(); // last (possibly incomplete) line stays in buffer
        for(const line of lines){
          if(!line.trim()) continue;
          const event = JSON.parse(line);
          if(event.type === "progress"){
            const pct = Math.round((event.current / event.total) * 100);
            $("bulkProgressFill").style.width = pct + "%";
            $("bulkProgressText").textContent = `Analyzing ${event.current} of ${event.total}… (${event.filename})`;
          } else if(event.type === "result"){
            finalPayload = event;
          }
        }
      }

      if(!finalPayload) throw new Error("No result received from server.");

      $("bulkProgressFill").style.width = "100%";
      $("bulkProgressText").textContent = `Analysis complete — ${finalPayload.candidates.length} resume(s) processed.`;

      if(finalPayload.warnings && finalPayload.warnings.length){
        showToast(finalPayload.warnings.join(" "), "");
      }

      state.lastBulkResult = finalPayload;
      renderBulkResults(finalPayload);

    } catch(err){
      $("bulkFormError").textContent = err.message || "Analysis failed.";
      showToast(err.message || "Analysis failed.", "error");
      $("bulkProgressBox").hidden = true;
    } finally {
      $("bulkAnalyzeBtn").disabled = false;
    }
  }

  function renderBulkResults(payload){
    const { candidates, stats } = payload;
    $("bulkResults").hidden = false;

    const statCards = [
      ["Total Resumes Analyzed", stats.total_resumes],
      ["Top Candidate", stats.top_candidate || "—"],
      ["Highest Score", stats.highest_score],
      ["Average Score", stats.average_score],
      ["Highly Recommended", stats.highly_recommended],
      ["Strong Candidate", stats.strong_candidate],
      ["Consider", stats.consider],
      ["Needs Improvement", stats.needs_improvement],
    ];
    $("bulkStatsGrid").innerHTML = statCards.map(([label,val])=>`
      <div class="stat-card"><div class="stat-label">${label}</div><div class="stat-value">${val}</div></div>
    `).join("");

    const tbody = $("rankingTableBody");
    tbody.innerHTML = "";
    candidates.forEach(c=>{
      const tr = document.createElement("tr");
      const missing = c.missing_skills.length ? c.missing_skills.join(", ") : "None";
      tr.innerHTML = `
        <td><input type="checkbox" class="compare-check" data-rank="${c.rank}"></td>
        <td class="rank-num">${c.rank}</td>
        <td>${escapeHtml(c.name)}<br><span style="color:var(--text-faint);font-size:11px;">${escapeHtml(c.source_file||"")}</span></td>
        <td class="score-cell" style="color:var(--${scoreColor(c.final_score)==="green"?"green":scoreColor(c.final_score)==="amber"?"amber":"red"})">${c.final_score}</td>
        <td>${c.skill_match_pct}%</td>
        <td>${c.experience_score}%</td>
        <td>${c.education_score}%</td>
        <td>${c.project_score}%</td>
        <td class="missing-cell">${escapeHtml(missing)}</td>
        <td><span class="badge ${badgeClassForRecommendation(c.recommendation)}">${c.recommendation}</span></td>
        <td><button class="btn-ghost-sm" data-candidate-report="${c.rank}">Download</button></td>
      `;
      tbody.appendChild(tr);
    });

    qsa(".compare-check", tbody).forEach(cb=>{
      cb.addEventListener("change", updateCompareButtonState);
    });
    qsa("[data-candidate-report]", tbody).forEach(btn=>{
      btn.addEventListener("click", ()=>{
        const rank = parseInt(btn.dataset.candidateReport);
        const candidate = candidates.find(c => c.rank === rank);
        downloadReport("candidate", { candidate });
      });
    });

    $("compareSection").hidden = true;
    updateCompareButtonState();
  }

  function updateCompareButtonState(){
    const checked = qsa(".compare-check:checked");
    $("compareBtn").disabled = checked.length < 2;
  }

  $("compareBtn").addEventListener("click", ()=>{
    const ranks = qsa(".compare-check:checked").map(cb => parseInt(cb.dataset.rank));
    const candidates = state.lastBulkResult.candidates.filter(c => ranks.includes(c.rank));
    renderComparison(candidates);
  });

  function renderComparison(candidates){
    const metrics = [
      ["Skill Match", "skill_match_pct"], ["Experience", "experience_score"],
      ["Education", "education_score"], ["Project Match", "project_score"],
      ["ATS Score", "ats_score"], ["Final Score", "final_score"],
    ];
    let html = "<thead><tr><th>Metric</th>";
    candidates.forEach(c => html += `<th>${escapeHtml(c.name)}</th>`);
    html += "</tr></thead><tbody>";
    metrics.forEach(([label, key])=>{
      const best = Math.max(...candidates.map(c => c[key]));
      html += `<tr><td>${label}</td>`;
      candidates.forEach(c=>{
        const isBest = c[key] === best;
        html += `<td class="${isBest?'best-cell':''}">${c[key]}${key.includes('score')&&key!=='final_score'?'%':''}</td>`;
      });
      html += "</tr>";
    });
    html += `<tr><td>Missing Skills</td>`;
    candidates.forEach(c => html += `<td style="font-size:11.5px;">${escapeHtml(c.missing_skills.join(", ")||"None")}</td>`);
    html += "</tr></tbody>";
    $("compareTable").innerHTML = html;
    $("compareSection").hidden = false;
    $("compareSection").scrollIntoView({behavior:"smooth", block:"nearest"});
  }

  $("downloadRankingBtn").addEventListener("click", ()=>{
    if(!state.lastBulkResult) return;
    downloadReport("ranking", { candidates: state.lastBulkResult.candidates, stats: state.lastBulkResult.stats });
  });
  $("downloadSkillGapBtn").addEventListener("click", ()=>{
    if(!state.lastBulkResult) return;
    downloadReport("skill_gap", { candidates: state.lastBulkResult.candidates });
  });

  $("bulkClearDataBtn").addEventListener("click", ()=>{
    state.bulk = { jdMode: "upload", jdFile: null, jdText: "", resumes: [] };
    state.lastBulkResult = null;
    $("bulkJdChip").hidden = true;
    $("bulkJdText").value = "";
    renderBulkResumeList();
    $("bulkResults").hidden = true;
    $("bulkProgressBox").hidden = true;
    showToast("Uploaded data cleared.", "success");
  });

  /* ============================================================
     INDIVIDUAL ANALYSIS — submit, render results
     ============================================================ */

  $("indAnalyzeBtn").addEventListener("click", runIndividualAnalysis);

  async function runIndividualAnalysis(){
    $("indFormError").textContent = "";

    if(!state.individual.resumeFile){
      $("indFormError").textContent = "No resume uploaded yet. Please upload your resume.";
      return;
    }
    if(state.individual.jdMode === "upload" && !state.individual.jdFile){
      $("indFormError").textContent = "Please upload a Job Description before analysis.";
      return;
    }
    if(state.individual.jdMode === "paste" && !$("indJdText").value.trim()){
      $("indFormError").textContent = "Please upload a Job Description before analysis.";
      return;
    }

    const form = new FormData();
    form.append("resume", state.individual.resumeFile, state.individual.resumeFile.name);
    if(state.individual.jdMode === "upload"){
      form.append("jd_file", state.individual.jdFile, state.individual.jdFile.name);
    } else {
      form.append("jd_text", $("indJdText").value.trim());
    }
    form.append("required_years", $("indRequiredYears").value);

    $("indAnalyzeBtn").disabled = true;
    $("indResults").hidden = true;
    $("indLoader").hidden = false;

    try{
      const response = await fetch("/analyze-individual", { method: "POST", body: form });
      const payload = await response.json();
      if(!response.ok) throw new Error(payload.error || "Analysis failed.");

      state.lastIndividualResult = payload.result;
      renderIndividualResult(payload.result);

    } catch(err){
      $("indFormError").textContent = err.message || "Analysis failed.";
      showToast(err.message || "Analysis failed.", "error");
    } finally {
      $("indAnalyzeBtn").disabled = false;
      $("indLoader").hidden = true;
    }
  }

  function renderIndividualResult(r){
    $("indResults").hidden = false;

    const circumference = 2 * Math.PI * 52;
    const ring = $("indScoreRing");
    ring.style.strokeDasharray = circumference;
    const offset = circumference - (r.final_score/100) * circumference;
    requestAnimationFrame(()=>{ ring.style.strokeDashoffset = offset; });
    const colorMap = { green: "#1f9d63", amber: "#c8860a", red: "#d1453b" };
    ring.style.stroke = colorMap[scoreColor(r.final_score)];
    $("indScoreNum").textContent = Math.round(r.final_score);
    $("indRecommendation").textContent = `${r.recommendation} · ${r.final_score}/100`;
    $("indHeatLabel").textContent = `Resume Heat Score: ${r.heat_score} (${r.heat_label})`;

    const metrics = [
      ["ATS Compatibility", r.ats_score + "/100", r.ats_score],
      ["Skill Match", r.skill_match_pct + "%", r.skill_match_pct],
      ["Keyword Match", r.keyword_match_pct + "%", r.keyword_match_pct],
      ["Experience Match", r.experience_score + "%", r.experience_score],
      ["Education Match", r.education_score + "%", r.education_score],
      ["Project Relevance", r.project_score + "%", r.project_score],
      ["Resume Completeness", r.resume_completeness + "%", r.resume_completeness],
      ["Hiring Confidence", r.hiring_confidence + "%", r.hiring_confidence],
    ];
    $("indMetricsGrid").innerHTML = metrics.map(([label,val,pct])=>`
      <div class="metric-card">
        <div class="m-label">${label}</div>
        <div class="m-val">${val}</div>
        <div class="metric-bar"><i style="width:${Math.min(pct,100)}%"></i></div>
      </div>
    `).join("");

    $("indMatchedSkills").innerHTML = r.matched_skills.length
      ? r.matched_skills.map(s=>`<span class="tag matched">${escapeHtml(s)}</span>`).join("")
      : `<span class="empty-note">No matched skills found.</span>`;
    $("indMissingSkills").innerHTML = r.missing_skills.length
      ? r.missing_skills.map(s=>`<span class="tag missing">${escapeHtml(s)}</span>`).join("")
      : `<span class="empty-note">No skill gaps — nice work.</span>`;

    $("indCompleteness").innerHTML = Object.entries(r.completeness_fields).map(([field,present])=>`
      <li class="${present?'yes':'no'}">${present?'✓':'✗'} ${field}</li>
    `).join("") + `<li style="margin-top:6px;font-weight:700;color:var(--navy);">Completeness: ${r.resume_completeness}%</li>`;

    $("indSuggestions").innerHTML = r.improvement_suggestions.map(s=>`<li>${escapeHtml(s)}</li>`).join("");

    const roadmap = r.learning_roadmap;
    $("indRoadmap").innerHTML = `
      <div class="roadmap-col high"><h4>High Priority</h4>
        <ul>${roadmap.high_priority.length ? roadmap.high_priority.map(s=>`<li>${escapeHtml(s)}</li>`).join("") : "<li>None</li>"}</ul>
      </div>
      <div class="roadmap-col medium"><h4>Medium Priority</h4>
        <ul>${roadmap.medium_priority.length ? roadmap.medium_priority.map(s=>`<li>${escapeHtml(s)}</li>`).join("") : "<li>None</li>"}</ul>
      </div>
      <div class="roadmap-col optional"><h4>Optional</h4>
        <ul>${roadmap.optional.length ? roadmap.optional.map(s=>`<li>${escapeHtml(s)}</li>`).join("") : "<li>None</li>"}</ul>
      </div>
    `;

    $("indProjectRelevance").textContent = r.project_relevance_explanation;

    $("indReadinessLabel").textContent = `${r.interview_readiness_label} (${r.interview_readiness}%)`;
    $("indInterviewTopics").innerHTML = r.interview_topics.map(t=>`<li>${escapeHtml(t)}</li>`).join("");

    $("indResults").scrollIntoView({behavior:"smooth", block:"start"});
  }

  $("downloadIndividualBtn").addEventListener("click", ()=>{
    if(!state.lastIndividualResult) return;
    downloadReport("individual", { result: state.lastIndividualResult });
  });
  $("downloadImprovementBtn").addEventListener("click", ()=>{
    if(!state.lastIndividualResult) return;
    downloadReport("improvement", { result: state.lastIndividualResult });
  });

  $("indClearDataBtn").addEventListener("click", ()=>{
    state.individual = { jdMode: "upload", jdFile: null, jdText: "", resumeFile: null };
    state.lastIndividualResult = null;
    $("indJdChip").hidden = true;
    $("indResumeChip").hidden = true;
    $("indJdText").value = "";
    $("indResults").hidden = true;
    showToast("Uploaded data cleared.", "success");
  });

  /* ============================================================
     REPORT DOWNLOAD (shared)
     ============================================================ */

  async function downloadReport(reportType, data){
    try{
      const response = await fetch("/report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ report_type: reportType, format: "txt", data }),
      });
      if(!response.ok){
        const err = await response.json().catch(()=>({error:"Report generation failed."}));
        throw new Error(err.error || "Report generation failed.");
      }
      const blob = await response.blob();
      const disposition = response.headers.get("Content-Disposition") || "";
      const match = disposition.match(/filename="([^"]+)"/);
      const filename = match ? match[1] : `${reportType}_report.txt`;

      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = filename;
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch(err){
      showToast(err.message || "Report download failed.", "error");
    }
  }

})();
