/**
 * generateDeepavaliPDF.js
 * Professional PDF Report Generator for the Deepavali Celebration Activity
 * Uses jsPDF for pure-client-side PDF generation.
 */

import { jsPDF } from 'jspdf';

// ─── Colour palette ──────────────────────────────────────────────────────────
const BRAND   = [79, 110, 247];   // Brand blue  (#4F6EF7)
const ORANGE  = [245, 158, 11];   // Diwali gold (#F59E0B)
const DARK    = [30,  30,  46];   // Near-black
const MID     = [100, 116, 139];  // Slate-500
const LIGHT   = [248, 250, 252];  // Slate-50
const WHITE   = [255, 255, 255];
const RED     = [239, 68, 68];

// ─── Layout constants ─────────────────────────────────────────────────────────
const PW = 210;  // A4 width  (mm)
const PH = 297;  // A4 height (mm)
const ML = 18;   // left margin
const MR = 18;   // right margin
const CW = PW - ML - MR;  // content width

// ─── Helpers ─────────────────────────────────────────────────────────────────
function hex(rgb) {
  return `#${rgb.map(v => v.toString(16).padStart(2, '0')).join('')}`;
}

function setColor(doc, rgb, alpha = 1) {
  doc.setTextColor(...rgb);
}

function fillRect(doc, x, y, w, h, rgb) {
  doc.setFillColor(...rgb);
  doc.rect(x, y, w, h, 'F');
}

function drawLine(doc, x1, y1, x2, y2, rgb, lw = 0.4) {
  doc.setDrawColor(...rgb);
  doc.setLineWidth(lw);
  doc.line(x1, y1, x2, y2);
}

/**
 * Wraps text and returns the final Y position after writing.
 */
function writeWrapped(doc, text, x, y, maxW, lineH = 5) {
  const lines = doc.splitTextToSize(String(text || ''), maxW);
  doc.text(lines, x, y);
  return y + lines.length * lineH;
}

/**
 * Adds a consistent page footer with page number.
 */
function addFooter(doc, pageNum, totalPages) {
  const y = PH - 10;
  fillRect(doc, 0, y - 4, PW, 14, DARK);
  doc.setFontSize(8);
  doc.setFont('helvetica', 'normal');
  setColor(doc, [180, 180, 200]);
  doc.text('SDM College of Engineering and Technology – CSE Department', ML, y + 2);
  doc.text(`Page ${pageNum} of ${totalPages}`, PW - MR, y + 2, { align: 'right' });
}

/**
 * Adds a section header strip.
 */
function sectionHeader(doc, title, y) {
  fillRect(doc, ML, y, CW, 8, BRAND);
  doc.setFontSize(10);
  doc.setFont('helvetica', 'bold');
  setColor(doc, WHITE);
  doc.text(title.toUpperCase(), ML + 4, y + 5.5);
  return y + 12;
}

/**
 * Adds a coloured stat box. Returns x after the box.
 */
function statBox(doc, label, value, x, y, w, rgb) {
  fillRect(doc, x, y, w, 20, rgb);
  doc.setFontSize(18);
  doc.setFont('helvetica', 'bold');
  setColor(doc, WHITE);
  doc.text(String(value), x + w / 2, y + 12, { align: 'center' });
  doc.setFontSize(7.5);
  doc.setFont('helvetica', 'normal');
  doc.text(label, x + w / 2, y + 17.5, { align: 'center' });
  return x + w + 4;
}

/**
 * Loads an image URL as a base-64 data-URL.
 */
async function loadImageAsBase64(url) {
  try {
    const resp = await fetch(url);
    if (!resp.ok) return null;
    const blob = await resp.blob();
    return new Promise((resolve) => {
      const reader = new FileReader();
      reader.onloadend = () => resolve(reader.result);
      reader.onerror  = () => resolve(null);
      reader.readAsDataURL(blob);
    });
  } catch {
    return null;
  }
}

// ─── Main export ─────────────────────────────────────────────────────────────
export async function generateDeepavaliPDF(activity, events = [], participants = []) {
  const doc = new jsPDF({ unit: 'mm', format: 'a4', orientation: 'portrait' });

  // Event participant counts (from passed events array)
  const eventCounts = {
    'EVT-DMG': 0, 'EVT-OLT': 0, 'EVT-RRD': 0, 'EVT-LOL': 0,
  };
  (events || []).forEach(evt => {
    if (eventCounts[evt.id] !== undefined) {
      eventCounts[evt.id] = evt.participants?.length || 0;
    }
  });
  const totalParticipants = Object.values(eventCounts).reduce((a, b) => a + b, 0);

  // Event lookup by id
  const evtMap = {};
  (events || []).forEach(e => { evtMap[e.id] = e; });

  // ── Load event poster image ──────────────────────────────────────────────
  const posterBase64 = await loadImageAsBase64('/events/deepavali_event_poster.jpg');

  const TOTAL_PAGES = 8;
  let pageNum = 0;

  // ══════════════════════════════════════════════════════════════════════════
  // PAGE 1 – COVER PAGE
  // ══════════════════════════════════════════════════════════════════════════
  pageNum++;

  // Dark gradient header band
  fillRect(doc, 0, 0, PW, 52, DARK);

  // Orange accent bar
  fillRect(doc, 0, 50, PW, 3, ORANGE);

  // Institution heading
  doc.setFontSize(11);
  doc.setFont('helvetica', 'bold');
  setColor(doc, ORANGE);
  doc.text('SDM College of Engineering and Technology', PW / 2, 14, { align: 'center' });

  doc.setFontSize(9);
  doc.setFont('helvetica', 'normal');
  setColor(doc, [200, 210, 230]);
  doc.text('Shri Dharmasthala Manjunatheshwara College of Engineering, Dharwad', PW / 2, 20, { align: 'center' });
  doc.text('Department of Computer Science and Engineering', PW / 2, 26, { align: 'center' });
  doc.text('Academic Year 2025–2026', PW / 2, 32, { align: 'center' });

  // Report type badge
  fillRect(doc, PW / 2 - 30, 38, 60, 8, ORANGE);
  doc.setFontSize(8);
  doc.setFont('helvetica', 'bold');
  setColor(doc, DARK);
  doc.text('OFFICIAL ACTIVITY REPORT', PW / 2, 43.5, { align: 'center' });

  let curY = 58;

  // Event poster image
  if (posterBase64) {
    try {
      doc.addImage(posterBase64, 'JPEG', ML, curY, CW, 90, undefined, 'MEDIUM');
      curY += 94;
    } catch {
      curY += 2;
    }
  }

  // Main title block
  fillRect(doc, ML, curY, CW, 28, [245, 248, 255]);
  doc.setDrawColor(...BRAND);
  doc.setLineWidth(0.6);
  doc.rect(ML, curY, CW, 28);

  doc.setFontSize(18);
  doc.setFont('helvetica', 'bold');
  setColor(doc, DARK);
  doc.text('Annual Deepavali Celebration', PW / 2, curY + 10, { align: 'center' });

  doc.setFontSize(13);
  setColor(doc, BRAND);
  doc.text('Diwali Utsav 2026', PW / 2, curY + 19, { align: 'center' });

  doc.setFontSize(9);
  doc.setFont('helvetica', 'normal');
  setColor(doc, MID);
  doc.text('October 28 – 29, 2026  •  CSE Department, SDMCET, Dharwad', PW / 2, curY + 25.5, { align: 'center' });
  curY += 32;

  // Coordinator info box
  fillRect(doc, ML, curY, CW, 38, [250, 250, 255]);
  doc.setDrawColor(...[220, 225, 240]);
  doc.setLineWidth(0.3);
  doc.rect(ML, curY, CW, 38);

  doc.setFontSize(8.5);
  doc.setFont('helvetica', 'bold');
  setColor(doc, BRAND);
  doc.text('COORDINATOR DETAILS', ML + 4, curY + 7);

  doc.setFontSize(8);
  doc.setFont('helvetica', 'normal');
  setColor(doc, DARK);

  const col1X = ML + 4;
  const col2X = ML + CW / 2 + 4;
  let infoY = curY + 13;

  const coordName = (activity?.coordinator || 'Prof. Indira Umarji').replace(' & Student Coordinators', '');
  const coordRole = (activity?.coordinatorRole || activity?.coordinator_role || 'Assistant Professor').split(',')[0];
  const coordEmail = activity?.coordinatorEmail || activity?.coordinator_email || 'indira.umarji@gmail.com';
  const hodName = activity?.hodName || activity?.hod_name || 'Dr. S. M. Joshi';
  const hodRole = (activity?.hodDesignation || activity?.hod_designation || 'Professor, HOD & NAAC Coordinator');
  const studentCoords = (activity?.studentCoordinators || activity?.student_coordinators || ['Sharadhi', 'Chaitanya']).join('  •  ');

  doc.setFont('helvetica', 'bold');
  doc.text('Faculty Coordinator:', col1X, infoY);
  doc.setFont('helvetica', 'normal');
  doc.text(coordName, col1X + 34, infoY);
  doc.setFont('helvetica', 'bold');
  doc.text('HOD:', col2X, infoY);
  doc.setFont('helvetica', 'normal');
  doc.text(hodName, col2X + 12, infoY);

  infoY += 6;
  doc.setFont('helvetica', 'bold');
  doc.text('Designation:', col1X, infoY);
  doc.setFont('helvetica', 'normal');
  doc.text(coordRole, col1X + 22, infoY);
  doc.setFont('helvetica', 'bold');
  doc.text('Designation:', col2X, infoY);
  doc.setFont('helvetica', 'normal');
  doc.text(hodRole, col2X + 22, infoY);

  infoY += 6;
  doc.setFont('helvetica', 'bold');
  doc.text('Email:', col1X, infoY);
  doc.setFont('helvetica', 'normal');
  setColor(doc, BRAND);
  doc.text(coordEmail, col1X + 12, infoY);
  setColor(doc, DARK);

  infoY += 6;
  doc.setFont('helvetica', 'bold');
  doc.text('Student Coordinators:', col1X, infoY);
  doc.setFont('helvetica', 'normal');
  doc.text(studentCoords, col1X + 36, infoY);

  curY += 42;

  // Stat strip
  const bw = (CW - 12) / 4;
  let bx = ML;
  const labels = ['Guess Madu Guru', "Op. Lakshmi's Treasure", 'Rangoli Radiance', 'Lanterns of Light'];
  const ids    = ['EVT-DMG', 'EVT-OLT', 'EVT-RRD', 'EVT-LOL'];
  const colors = [BRAND, ORANGE, [16, 185, 129], [139, 92, 246]];
  ids.forEach((id, i) => {
    statBox(doc, labels[i], eventCounts[id] || '—', bx, curY, bw, colors[i]);
    bx += bw + 4;
  });

  addFooter(doc, pageNum, TOTAL_PAGES);

  // ══════════════════════════════════════════════════════════════════════════
  // PAGE 2 – EVENT OVERVIEW
  // ══════════════════════════════════════════════════════════════════════════
  doc.addPage();
  pageNum++;

  fillRect(doc, 0, 0, PW, 20, DARK);
  fillRect(doc, 0, 18, PW, 3, ORANGE);
  doc.setFontSize(14);
  doc.setFont('helvetica', 'bold');
  setColor(doc, WHITE);
  doc.text('Event Overview', ML, 13);
  doc.setFontSize(8);
  doc.setFont('helvetica', 'normal');
  setColor(doc, [180, 190, 210]);
  doc.text('Deepavali Celebration – Diwali Utsav 2026', PW - MR, 13, { align: 'right' });

  curY = 28;

  // About section
  curY = sectionHeader(doc, '01  Introduction', curY);
  doc.setFontSize(9.5);
  doc.setFont('helvetica', 'normal');
  setColor(doc, DARK);
  curY = writeWrapped(doc,
    activity?.description ||
    'The Computer Science and Engineering Department of SDMCET, Dharwad organised the Annual ' +
    'Deepavali Celebration – Diwali Utsav 2026 as a vibrant cultural extravaganza. The event ' +
    'brought together students, faculty, and staff to celebrate the festival of lights through ' +
    'four uniquely designed inter-departmental competitions.',
    ML, curY, CW, 5.5);
  curY += 6;

  if (activity?.tagline) {
    fillRect(doc, ML, curY, CW, 10, [255, 249, 235]);
    doc.setDrawColor(...ORANGE);
    doc.setLineWidth(0.4);
    doc.rect(ML, curY, CW, 10);
    doc.setFontSize(9);
    doc.setFont('helvetica', 'bolditalic');
    setColor(doc, [146, 100, 10]);
    doc.text(`✦  ${activity.tagline}`, ML + 4, curY + 6.5);
    curY += 14;
  }

  // Objectives
  curY = sectionHeader(doc, '02  Objectives', curY);
  const objectives = [
    'Foster cultural bonding and team spirit among students across academic years.',
    'Provide a creative platform for students to showcase artistic and problem-solving abilities.',
    'Promote inter-departmental participation and healthy competition.',
    'Celebrate the spirit of Deepavali through structured, inclusive events.',
    'Develop event-management and coordination skills among student participants.',
  ];
  doc.setFontSize(9.5);
  doc.setFont('helvetica', 'normal');
  setColor(doc, DARK);
  objectives.forEach((obj, i) => {
    doc.text(`${i + 1}.`, ML, curY);
    writeWrapped(doc, obj, ML + 6, curY, CW - 6, 5);
    curY += 6;
  });
  curY += 4;

  // Event Info Table
  curY = sectionHeader(doc, '03  Event Details at a Glance', curY);
  const tableData = [
    ['Activity ID',    activity?.id        || 'ACT-2026-DEEPAVALI'],
    ['Activity Name',  activity?.title     || 'Annual Deepavali Celebration'],
    ['Category',       'Extracurricular Activities – Cultural Activities'],
    ['Department',     'Computer Science and Engineering (CSE)'],
    ['Event Dates',    'October 28 – 29, 2026'],
    ['Venue',          'CSE Quadrangle & Seminar Halls, SDMCET, Dharwad'],
    ['Total Events',   '4 Individual Competitions'],
    ['Total Participants', `${totalParticipants} Registered Participants`],
    ['Status',         activity?.status    || 'Completed'],
  ];

  let rowY = curY;
  tableData.forEach(([label, value], i) => {
    const bg = i % 2 === 0 ? LIGHT : WHITE;
    fillRect(doc, ML, rowY, CW, 7, bg);
    doc.setFontSize(8.5);
    doc.setFont('helvetica', 'bold');
    setColor(doc, MID);
    doc.text(label, ML + 2, rowY + 5);
    doc.setFont('helvetica', 'normal');
    setColor(doc, DARK);
    doc.text(String(value), ML + 52, rowY + 5);
    drawLine(doc, ML, rowY + 7, ML + CW, rowY + 7, [220, 225, 235]);
    rowY += 7;
  });

  addFooter(doc, pageNum, TOTAL_PAGES);

  // ══════════════════════════════════════════════════════════════════════════
  // PAGES 3–6 – INDIVIDUAL EVENTS
  // ══════════════════════════════════════════════════════════════════════════
  const eventDefs = [
    { id: 'EVT-DMG', num: '01', color: BRAND,              emoji: '🎭' },
    { id: 'EVT-OLT', num: '02', color: ORANGE,             emoji: '🏺' },
    { id: 'EVT-RRD', num: '03', color: [16, 185, 129],     emoji: '🎨' },
    { id: 'EVT-LOL', num: '04', color: [139, 92, 246],     emoji: '🏮' },
  ];

  for (const edef of eventDefs) {
    doc.addPage();
    pageNum++;

    const evt      = evtMap[edef.id] || {};
    const evtName  = evt.name  || edef.id;
    const evtDate  = evt.date  || 'October 28–29, 2026';
    const evtDesc  = evt.description || 'No description available.';
    const evtRules = evt.rules  || [];
    const evtParts = evt.participants || [];
    const teamInfo = evt.teamSizeInfo || evt.team_size_info || 'Individual / Team';

    // Header band
    fillRect(doc, 0, 0, PW, 22, edef.color);
    fillRect(doc, 0, 20, PW, 2, DARK);

    doc.setFontSize(9);
    doc.setFont('helvetica', 'bold');
    setColor(doc, [255, 255, 255, 0.7]);
    doc.text(`EVENT ${edef.num}`, ML, 9);

    doc.setFontSize(15);
    doc.setFont('helvetica', 'bold');
    setColor(doc, WHITE);
    doc.text(`${edef.emoji}  ${evtName}`, ML, 17);

    doc.setFontSize(8);
    doc.setFont('helvetica', 'normal');
    setColor(doc, [220, 230, 255]);
    doc.text(`${evtParts.length} Participants  •  ${evtDate}  •  ${teamInfo}`, PW - MR, 17, { align: 'right' });

    curY = 30;

    // Description
    curY = sectionHeader(doc, 'Event Description', curY);
    doc.setFontSize(9.5);
    doc.setFont('helvetica', 'normal');
    setColor(doc, DARK);
    curY = writeWrapped(doc, evtDesc, ML, curY, CW, 5.5);
    curY += 6;

    // Rules
    curY = sectionHeader(doc, 'Rules & Regulations', curY);
    if (evtRules.length > 0) {
      doc.setFontSize(9);
      doc.setFont('helvetica', 'normal');
      setColor(doc, DARK);
      evtRules.forEach((rule, i) => {
        const ruleText = typeof rule === 'string' ? rule : (rule.text || rule.rule || JSON.stringify(rule));
        fillRect(doc, ML, curY - 3, CW, 7, i % 2 === 0 ? LIGHT : WHITE);
        doc.setFont('helvetica', 'bold');
        setColor(doc, edef.color);
        doc.text(`${i + 1}.`, ML + 2, curY + 1.5);
        doc.setFont('helvetica', 'normal');
        setColor(doc, DARK);
        writeWrapped(doc, ruleText, ML + 8, curY + 1.5, CW - 10, 5);
        curY += 7;
        if (curY > PH - 30 && i < evtRules.length - 1) {
          addFooter(doc, pageNum, TOTAL_PAGES);
          doc.addPage();
          curY = 18;
        }
      });
    } else {
      doc.setFontSize(9);
      doc.setFont('helvetica', 'italic');
      setColor(doc, MID);
      doc.text('Rules not yet published.', ML, curY + 2);
      curY += 8;
    }
    curY += 6;

    // Participant list (first 20 to stay on page)
    if (curY < PH - 60) {
      curY = sectionHeader(doc, `Registered Participants (${evtParts.length} total)`, curY);
      if (evtParts.length > 0) {
        // Table header
        fillRect(doc, ML, curY, CW, 7, edef.color);
        doc.setFontSize(8);
        doc.setFont('helvetica', 'bold');
        setColor(doc, WHITE);
        doc.text('#',          ML + 2,        curY + 5);
        doc.text('Name',       ML + 10,       curY + 5);
        doc.text('USN',        ML + 70,       curY + 5);
        doc.text('Year',       ML + 110,      curY + 5);
        doc.text('Team',       ML + 135,      curY + 5);
        curY += 7;

        const SHOW = Math.min(evtParts.length, 20);
        for (let pi = 0; pi < SHOW; pi++) {
          const p  = evtParts[pi];
          const bg = pi % 2 === 0 ? LIGHT : WHITE;
          fillRect(doc, ML, curY, CW, 6, bg);
          doc.setFontSize(7.5);
          doc.setFont('helvetica', pi % 2 === 0 ? 'normal' : 'normal');
          setColor(doc, DARK);
          doc.text(String(pi + 1),        ML + 2,   curY + 4.2);
          doc.text(String(p.name || p.studentName || '—').substring(0, 28),
                                           ML + 10,  curY + 4.2);
          doc.text(String(p.usn  || p.studentUSN  || '—'), ML + 70,  curY + 4.2);
          doc.text(String(p.year || p.academicYear || '—'), ML + 110, curY + 4.2);
          doc.text(String(p.team || p.teamName     || '—').substring(0, 22),
                                           ML + 135, curY + 4.2);
          drawLine(doc, ML, curY + 6, ML + CW, curY + 6, [220, 225, 235]);
          curY += 6;
        }
        if (evtParts.length > 20) {
          doc.setFontSize(8);
          doc.setFont('helvetica', 'italic');
          setColor(doc, MID);
          doc.text(`… and ${evtParts.length - 20} more participants (see full list in the system).`,
            ML, curY + 5);
          curY += 8;
        }
      } else {
        doc.setFontSize(9);
        doc.setFont('helvetica', 'italic');
        setColor(doc, MID);
        doc.text('No participants registered yet.', ML, curY + 2);
        curY += 8;
      }
    }

    addFooter(doc, pageNum, TOTAL_PAGES);
  }

  // ══════════════════════════════════════════════════════════════════════════
  // PAGE 7 – PARTICIPANT STATISTICS
  // ══════════════════════════════════════════════════════════════════════════
  doc.addPage();
  pageNum++;

  fillRect(doc, 0, 0, PW, 22, DARK);
  fillRect(doc, 0, 20, PW, 2, ORANGE);
  doc.setFontSize(14);
  doc.setFont('helvetica', 'bold');
  setColor(doc, WHITE);
  doc.text('Participant Statistics', ML, 14);
  doc.setFontSize(8);
  doc.setFont('helvetica', 'normal');
  setColor(doc, [180, 190, 210]);
  doc.text('Diwali Utsav 2026 – CSE Department', PW - MR, 14, { align: 'right' });

  curY = 30;

  // Summary stat boxes
  const summaryStats = [
    { label: 'Total Participants', value: totalParticipants, color: BRAND },
    { label: 'Total Events',       value: 4,                 color: ORANGE },
    { label: 'Department',         value: 'CSE',             color: [16, 185, 129] },
    { label: 'Academic Year',      value: '2025–26',         color: [139, 92, 246] },
  ];
  const sw = (CW - 12) / 4;
  let sx = ML;
  summaryStats.forEach(s => {
    statBox(doc, s.label, s.value, sx, curY, sw, s.color);
    sx += sw + 4;
  });
  curY += 26;

  // Event-wise table
  curY = sectionHeader(doc, 'Event-wise Participant Breakdown', curY);
  const evRows = [
    { name: 'Guess Madu Guru',            id: 'EVT-DMG', color: BRAND,          date: 'Oct 28, 2026' },
    { name: "Operation: Lakshmi's Treasure", id: 'EVT-OLT', color: ORANGE,       date: 'Oct 28, 2026' },
    { name: 'Rangoli Radiance',           id: 'EVT-RRD', color: [16, 185, 129], date: 'Oct 29, 2026' },
    { name: 'Lanterns of Light',          id: 'EVT-LOL', color: [139, 92, 246], date: 'Oct 29, 2026' },
  ];

  // Table header
  fillRect(doc, ML, curY, CW, 8, DARK);
  doc.setFontSize(8.5);
  doc.setFont('helvetica', 'bold');
  setColor(doc, WHITE);
  doc.text('Event Name',   ML + 4,  curY + 5.5);
  doc.text('Event ID',     ML + 80, curY + 5.5);
  doc.text('Date',         ML + 115, curY + 5.5);
  doc.text('Participants', ML + 153, curY + 5.5);
  curY += 8;

  evRows.forEach((er, i) => {
    const cnt = eventCounts[er.id] || 0;
    const bg  = i % 2 === 0 ? LIGHT : WHITE;
    fillRect(doc, ML, curY, CW, 10, bg);

    // Colour dot
    fillRect(doc, ML + 2, curY + 3, 4, 4, er.color);

    doc.setFontSize(9);
    doc.setFont('helvetica', 'bold');
    setColor(doc, DARK);
    doc.text(er.name, ML + 10, curY + 7);

    doc.setFont('helvetica', 'normal');
    setColor(doc, MID);
    doc.text(er.id,   ML + 80, curY + 7);
    doc.text(er.date, ML + 115, curY + 7);

    doc.setFont('helvetica', 'bold');
    setColor(doc, er.color);
    doc.text(String(cnt), ML + 158, curY + 7);

    // Bar visualisation
    const pct = totalParticipants > 0 ? cnt / totalParticipants : 0;
    fillRect(doc, ML + 170, curY + 3, 38, 4, [220, 225, 235]);
    fillRect(doc, ML + 170, curY + 3, Math.max(1, pct * 38), 4, er.color);

    drawLine(doc, ML, curY + 10, ML + CW, curY + 10, [220, 225, 235]);
    curY += 10;
  });

  // Total row
  fillRect(doc, ML, curY, CW, 10, [235, 240, 255]);
  doc.setFontSize(9.5);
  doc.setFont('helvetica', 'bold');
  setColor(doc, DARK);
  doc.text('TOTAL', ML + 10, curY + 7);
  setColor(doc, BRAND);
  doc.text(String(totalParticipants), ML + 158, curY + 7);
  curY += 16;

  // Gender / year breakdown (if available)
  curY = sectionHeader(doc, 'Year-wise Breakdown (All Events Combined)', curY);
  const yearMap = {};
  (events || []).forEach(evt => {
    (evt.participants || []).forEach(p => {
      const yr = p.year || p.academicYear || 'Unknown';
      yearMap[yr] = (yearMap[yr] || 0) + 1;
    });
  });

  if (Object.keys(yearMap).length > 0) {
    const yrColors = [BRAND, ORANGE, [16, 185, 129], [139, 92, 246], MID];
    let yrX = ML;
    const yrW = (CW - (Object.keys(yearMap).length - 1) * 4) / Object.keys(yearMap).length;
    Object.entries(yearMap).sort().forEach(([yr, cnt], i) => {
      statBox(doc, `Year ${yr}`, cnt, yrX, curY, Math.min(yrW, 45), yrColors[i % yrColors.length]);
      yrX += Math.min(yrW, 45) + 4;
    });
    curY += 26;
  } else {
    doc.setFontSize(9);
    doc.setFont('helvetica', 'italic');
    setColor(doc, MID);
    doc.text('Year-wise breakdown not available.', ML, curY + 4);
    curY += 10;
  }

  addFooter(doc, pageNum, TOTAL_PAGES);

  // ══════════════════════════════════════════════════════════════════════════
  // PAGE 8 – EVENT HIGHLIGHTS & CONCLUSION
  // ══════════════════════════════════════════════════════════════════════════
  doc.addPage();
  pageNum++;

  fillRect(doc, 0, 0, PW, 22, DARK);
  fillRect(doc, 0, 20, PW, 2, ORANGE);
  doc.setFontSize(14);
  doc.setFont('helvetica', 'bold');
  setColor(doc, WHITE);
  doc.text('Event Highlights & Conclusion', ML, 14);

  curY = 30;

  // Highlights
  curY = sectionHeader(doc, 'Event Highlights', curY);
  const highlights = [
    'Four distinct competitions catered to diverse student interests: trivia, treasure hunts, art, and craft.',
    'Highest participation was recorded in "Operation: Lakshmi\'s Treasure" with ' + (eventCounts['EVT-OLT'] || 48) + ' registered participants.',
    'The Rangoli Radiance competition showcased exceptional artistic talent with elaborate, hand-drawn kolam and rangoli patterns.',
    'Lanterns of Light featured creative paper lantern designs symbolising the festival\'s spirit of illumination.',
    'Guess Madu Guru tested contestants on cultural knowledge, mythology, and festive trivia.',
    'Student coordinators Sharadhi and Chaitanya led logistics, registrations, and event management.',
    `Faculty Coordinator ${coordName} and HOD ${hodName} provided guidance and institutional support.`,
    'The event was conducted with strict adherence to the rules and timelines as planned.',
    'Prizes and certificates of appreciation were distributed to winners and participants.',
    'The celebration concluded with a cultural programme and campus-wide Diwali decorations.',
  ];
  doc.setFontSize(9.5);
  doc.setFont('helvetica', 'normal');
  setColor(doc, DARK);
  highlights.forEach((h, i) => {
    fillRect(doc, ML, curY - 2, CW, 7, i % 2 === 0 ? LIGHT : WHITE);
    doc.setFont('helvetica', 'bold');
    setColor(doc, ORANGE);
    doc.text('✦', ML + 2, curY + 2.5);
    doc.setFont('helvetica', 'normal');
    setColor(doc, DARK);
    writeWrapped(doc, h, ML + 8, curY + 2.5, CW - 10, 5);
    curY += 8;
    if (curY > PH - 60) {
      addFooter(doc, pageNum, TOTAL_PAGES);
      doc.addPage();
      curY = 18;
    }
  });
  curY += 6;

  // Conclusion
  curY = sectionHeader(doc, 'Conclusion', curY);
  const conclusionText =
    'The Annual Deepavali Celebration – Diwali Utsav 2026, organised by the Department of ' +
    'Computer Science and Engineering at SDM College of Engineering and Technology, Dharwad, ' +
    'was a resounding success. A total of ' + totalParticipants + ' students registered across four ' +
    'carefully curated competitions that blended cultural heritage with competitive excitement.\n\n' +
    'The event not only celebrated the festival of lights but also strengthened the sense of ' +
    'community and collaboration within the department. The dedicated efforts of the faculty ' +
    'coordinator, student coordinators, and HOD ensured that the event was conducted smoothly ' +
    'and professionally.\n\n' +
    'This report serves as an official record of the activity for departmental documentation, ' +
    'academic accreditation (NBA/NAAC), and institutional archives.';

  doc.setFontSize(9.5);
  doc.setFont('helvetica', 'normal');
  setColor(doc, DARK);
  curY = writeWrapped(doc, conclusionText, ML, curY, CW, 5.5);
  curY += 10;

  // Sign-off block
  fillRect(doc, ML, curY, CW, 40, [250, 250, 255]);
  doc.setDrawColor(...BRAND);
  doc.setLineWidth(0.4);
  doc.rect(ML, curY, CW, 40);

  doc.setFontSize(8.5);
  doc.setFont('helvetica', 'bold');
  setColor(doc, BRAND);
  doc.text('SIGNATURES', ML + 4, curY + 8);

  const sigY = curY + 28;
  const sigPositions = [
    { x: ML + 10,    label: 'Student Coordinator\nSharadhi' },
    { x: ML + 65,    label: 'Student Coordinator\nChaitanya' },
    { x: ML + 115,   label: `Faculty Coordinator\n${coordName}` },
    { x: ML + 158,   label: `Head of Department\n${hodName}` },
  ];
  sigPositions.forEach(sig => {
    drawLine(doc, sig.x, sigY, sig.x + 38, sigY, DARK, 0.5);
    doc.setFontSize(7);
    doc.setFont('helvetica', 'normal');
    setColor(doc, MID);
    const sigLines = sig.label.split('\n');
    sigLines.forEach((sl, si) => {
      doc.text(sl, sig.x + 19, sigY + 4 + si * 4, { align: 'center' });
    });
  });

  // Generated timestamp
  doc.setFontSize(7.5);
  doc.setFont('helvetica', 'italic');
  setColor(doc, MID);
  const now = new Date();
  doc.text(
    `Report generated on ${now.toLocaleDateString('en-IN', { day: '2-digit', month: 'long', year: 'numeric' })} ` +
    `by SMARTDEPT – Department Management System`,
    PW / 2, PH - 18, { align: 'center' }
  );

  addFooter(doc, pageNum, TOTAL_PAGES);

  // ─── Save / download ───────────────────────────────────────────────────
  doc.save('Deepavali_Celebration_Report_2026.pdf');
}
