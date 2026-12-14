import React, { useState, useEffect, useCallback } from 'react';
import {
  Upload,
  FileSpreadsheet,
  FileCode,
  Image as ImageIcon,
  Download,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Eye,
  Plus,
  Save,
  UserPlus,
  ClipboardCheck,
} from 'lucide-react';
import { Card, CardHeader, CardBody } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { Modal } from '../ui/Modal';
import { eventDocsApi } from '../../api/client';

const FILE_CATEGORIES = [
  'Participants',
  'Attendance',
  'Photos',
  'Budget',
  'Feedback',
  'Schedule',
  'Certificate',
  'Supporting',
];

export const EventDocumentationTab = ({ activity, onActivityMutated }) => {
  const [entryMode, setEntryMode] = useState('upload'); // upload | manual
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  // Upload form
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadCat, setUploadCat] = useState('Participants');
  const [uploadCaption, setUploadCaption] = useState('');
  const [uploading, setUploading] = useState(false);

  // Extraction review modal
  const [reviewData, setReviewData] = useState(null);
  const [selectedEventId, setSelectedEventId] = useState('');
  const [checkedUsns, setCheckedUsns] = useState(new Set());
  const [editedText, setEditedText] = useState('');
  const [deciding, setDeciding] = useState(false);

  // Photo thumbnails
  const [photoUrls, setPhotoUrls] = useState({});

  // Option 1: Manual Entry form
  const [manualForm, setManualForm] = useState({
    description: activity?.description || '',
    objectives: activity?.objectives || '',
    organizing_committee: activity?.organizing_committee || '',
    achievements_outcomes: activity?.achievements_outcomes || '',
    date: activity?.date || '',
    venue: activity?.venue || '',
    coordinator: activity?.coordinator || '',
    student_coordinators: (activity?.studentCoordinators || activity?.student_coordinators || []).join(', '),
  });
  const [manualParts, setManualParts] = useState([{ name: '', usn: '', academic_year: '3rd Year', email: '', team_members: 'Individual' }]);
  const [manualAtt, setManualAtt] = useState({ session_name: `${activity?.title || 'Event'} — Attendance`, total_registered: '', present_count: '', notes: '' });
  const [savingManual, setSavingManual] = useState(false);

  const loadDocs = useCallback(async () => {
    if (!activity?.id) return;
    setLoading(true);
    try {
      const list = await eventDocsApi.listDocuments(activity.id);
      setDocs(Array.isArray(list) ? list : []);
    } catch (err) {
      setErrorMsg(err.message || 'Unable to load activity documents.');
    } finally {
      setLoading(false);
    }
  }, [activity?.id]);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  // Fetch authenticated object URLs for image thumbnails
  useEffect(() => {
    let active = true;
    const imgDocs = docs.filter((d) => d.is_image && d.has_file && !photoUrls[d.id]);
    imgDocs.forEach(async (d) => {
      const url = await eventDocsApi.fetchPhotoBlobUrl(activity.id, d.id).catch(() => null);
      if (active && url) {
        setPhotoUrls((prev) => ({ ...prev, [d.id]: url }));
      }
    });
    return () => { active = false; };
  }, [docs, activity?.id]);

  const notifyOk = (msg) => {
    setStatusMsg(msg);
    setTimeout(() => setStatusMsg(''), 4000);
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!uploadFile) return;
    setUploading(true);
    setErrorMsg('');
    try {
      const res = await eventDocsApi.uploadDocument(activity.id, uploadFile, uploadCat, uploadCaption);
      setUploadFile(null);
      setUploadCaption('');
      notifyOk(`Uploaded "${res.document.name}" (${res.document.extraction_status}). Review extraction before importing.`);
      await loadDocs();
      if (res.document?.id) {
        await handleOpenReview(res.document.id);
      }
    } catch (err) {
      setErrorMsg(err.message || 'Upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleOpenReview = async (docId) => {
    setErrorMsg('');
    try {
      const ex = await eventDocsApi.getExtraction(activity.id, docId);
      setReviewData(ex);
      setEditedText(ex.parsed?.text_preview || ex.parsed?.ocr_text || '');
      const validList = ex.participant_match?.valid || [];
      setCheckedUsns(new Set(validList.map((v) => v.usn)));
      setSelectedEventId(activity?.events?.[0]?.id || '');
    } catch (err) {
      setErrorMsg(err.message || 'Could not load extraction preview.');
    }
  };

  const handleApproveOrReject = async (action) => {
    if (!reviewData) return;
    setDeciding(true);
    setErrorMsg('');
    try {
      const approvedParticipants =
        action === 'approve' && reviewData.participant_match?.valid
          ? reviewData.participant_match.valid.filter((v) => checkedUsns.has(v.usn))
          : null;

      const res = await eventDocsApi.decideExtraction(activity.id, reviewData.document.id, {
        action,
        event_id: selectedEventId || null,
        approved_participants: approvedParticipants,
        edited_text: editedText || null,
      });

      setReviewData(null);
      notifyOk(
        action === 'approve'
          ? `Approved extraction! Imported ${res.imported_participants} SPREADSHEET_IMPORT participant(s).`
          : 'Extraction marked Rejected.'
      );
      await loadDocs();
      if (onActivityMutated) await onActivityMutated();
    } catch (err) {
      setErrorMsg(err.message || 'Could not process extraction decision.');
    } finally {
      setDeciding(false);
    }
  };

  const handleSaveManualDetails = async (e) => {
    e.preventDefault();
    setSavingManual(true);
    setErrorMsg('');
    try {
      await eventDocsApi.saveManualDetails(activity.id, {
        ...manualForm,
        student_coordinators: manualForm.student_coordinators
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
      });
      notifyOk('Manual event details saved to PostgreSQL.');
      if (onActivityMutated) await onActivityMutated();
    } catch (err) {
      setErrorMsg(err.message || 'Failed to save manual event details.');
    } finally {
      setSavingManual(false);
    }
  };

  const handleSaveManualParticipants = async (e) => {
    e.preventDefault();
    const cleaned = manualParts.filter((p) => p.name.trim());
    if (!cleaned.length) return;
    setSavingManual(true);
    setErrorMsg('');
    try {
      const res = await eventDocsApi.addManualParticipants(activity.id, cleaned);
      setManualParts([{ name: '', usn: '', academic_year: '3rd Year', email: '', team_members: 'Individual' }]);
      notifyOk(`Saved ${res.added} MANUAL_ENTRY participant(s) (${res.skipped_duplicates} duplicates skipped).`);
      if (onActivityMutated) await onActivityMutated();
    } catch (err) {
      setErrorMsg(err.message || 'Failed to save participants.');
    } finally {
      setSavingManual(false);
    }
  };

  const handleSaveAttendance = async (e) => {
    e.preventDefault();
    setSavingManual(true);
    setErrorMsg('');
    try {
      await eventDocsApi.saveAttendanceSummary(activity.id, {
        session_name: manualAtt.session_name,
        total_registered: parseInt(manualAtt.total_registered, 10) || 0,
        present_count: parseInt(manualAtt.present_count, 10) || 0,
        notes: manualAtt.notes,
      });
      notifyOk('Attendance summary saved to PostgreSQL.');
      if (onActivityMutated) await onActivityMutated();
    } catch (err) {
      setErrorMsg(err.message || 'Failed to save attendance.');
    } finally {
      setSavingManual(false);
    }
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '10px' }}>
        <div>
          <h4 style={{ fontSize: '16px', fontWeight: 700, color: 'var(--text-primary)' }}>
            Event Documentation & Records — {activity.title}
          </h4>
          <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
            Isolated per-activity repository • Choose Manual Entry or Document Upload & Human-Approved Extraction
          </p>
        </div>
        <div style={{ display: 'flex', gap: '8px' }}>
          <Button variant={entryMode === 'upload' ? 'primary' : 'outline'} size="xs" icon={<Upload size={13} />} onClick={() => setEntryMode('upload')}>
            Option 2: Upload & Extract
          </Button>
          <Button variant={entryMode === 'manual' ? 'primary' : 'outline'} size="xs" icon={<ClipboardCheck size={13} />} onClick={() => setEntryMode('manual')}>
            Option 1: Manual Entry
          </Button>
        </div>
      </div>

      {statusMsg && (
        <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.12)', color: '#065F46', fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <CheckCircle2 size={15} /> <span>{statusMsg}</span>
        </div>
      )}
      {errorMsg && (
        <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(239,68,68,0.12)', color: '#B91C1C', fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <AlertTriangle size={15} /> <span>{errorMsg}</span>
        </div>
      )}

      {entryMode === 'manual' ? (
        <div style={{ display: 'grid', gap: '16px' }}>
          <Card>
            <CardHeader title="Activity Overview, Committee, Objectives & Outcomes" subtitle="Updates PostgreSQL directly for accurate event reporting" />
            <CardBody>
              <form onSubmit={handleSaveManualDetails} style={{ display: 'grid', gap: '12px' }}>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '10px' }}>
                  <div>
                    <label className="form-label">Date</label>
                    <input className="form-input" value={manualForm.date} onChange={(e) => setManualForm({ ...manualForm, date: e.target.value })} />
                  </div>
                  <div>
                    <label className="form-label">Venue</label>
                    <input className="form-input" value={manualForm.venue} onChange={(e) => setManualForm({ ...manualForm, venue: e.target.value })} />
                  </div>
                  <div>
                    <label className="form-label">Faculty Coordinator</label>
                    <input className="form-input" value={manualForm.coordinator} onChange={(e) => setManualForm({ ...manualForm, coordinator: e.target.value })} />
                  </div>
                  <div>
                    <label className="form-label">Student Coordinators (comma separated)</label>
                    <input className="form-input" value={manualForm.student_coordinators} onChange={(e) => setManualForm({ ...manualForm, student_coordinators: e.target.value })} />
                  </div>
                </div>
                <div>
                  <label className="form-label">Event Description</label>
                  <textarea className="form-input" rows={2} value={manualForm.description} onChange={(e) => setManualForm({ ...manualForm, description: e.target.value })} />
                </div>
                <div>
                  <label className="form-label">Objectives</label>
                  <textarea className="form-input" rows={2} placeholder="Key objectives of this event..." value={manualForm.objectives} onChange={(e) => setManualForm({ ...manualForm, objectives: e.target.value })} />
                </div>
                <div>
                  <label className="form-label">Organizing Committee</label>
                  <textarea className="form-input" rows={2} placeholder="Committee members and roles..." value={manualForm.organizing_committee} onChange={(e) => setManualForm({ ...manualForm, organizing_committee: e.target.value })} />
                </div>
                <div>
                  <label className="form-label">Achievements & Outcomes</label>
                  <textarea className="form-input" rows={2} placeholder="Winners, learnings, outcomes..." value={manualForm.achievements_outcomes} onChange={(e) => setManualForm({ ...manualForm, achievements_outcomes: e.target.value })} />
                </div>
                <div>
                  <Button type="submit" variant="primary" size="sm" icon={<Save size={14} />} disabled={savingManual}>
                    {savingManual ? 'Saving...' : 'Save Event Details'}
                  </Button>
                </div>
              </form>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Manual Participant Entry (Source: MANUAL_ENTRY)" subtitle="Add multiple participants without modifying portal registrations" />
            <CardBody>
              <form onSubmit={handleSaveManualParticipants} style={{ display: 'grid', gap: '10px' }}>
                {manualParts.map((mp, idx) => (
                  <div key={idx} style={{ display: 'grid', gridTemplateColumns: '1.3fr 1fr 0.9fr 1.2fr 1fr', gap: '8px' }}>
                    <input className="form-input" placeholder="Student Name *" value={mp.name} onChange={(e) => setManualParts((prev) => prev.map((r, i) => (i === idx ? { ...r, name: e.target.value } : r)))} required />
                    <input className="form-input" placeholder="USN" value={mp.usn} onChange={(e) => setManualParts((prev) => prev.map((r, i) => (i === idx ? { ...r, usn: e.target.value } : r)))} />
                    <input className="form-input" placeholder="Year" value={mp.academic_year} onChange={(e) => setManualParts((prev) => prev.map((r, i) => (i === idx ? { ...r, academic_year: e.target.value } : r)))} />
                    <input className="form-input" placeholder="Email" value={mp.email} onChange={(e) => setManualParts((prev) => prev.map((r, i) => (i === idx ? { ...r, email: e.target.value } : r)))} />
                    <input className="form-input" placeholder="Team" value={mp.team_members} onChange={(e) => setManualParts((prev) => prev.map((r, i) => (i === idx ? { ...r, team_members: e.target.value } : r)))} />
                  </div>
                ))}
                <div style={{ display: 'flex', gap: '8px' }}>
                  <Button type="button" variant="outline" size="xs" icon={<Plus size={13} />} onClick={() => setManualParts([...manualParts, { name: '', usn: '', academic_year: '3rd Year', email: '', team_members: 'Individual' }])}>
                    Add Row
                  </Button>
                  <Button type="submit" variant="primary" size="xs" icon={<UserPlus size={13} />} disabled={savingManual}>
                    Save Manual Participants
                  </Button>
                </div>
              </form>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Record Attendance Session Summary" subtitle="Adds verified session totals to attendance_sessions" />
            <CardBody>
              <form onSubmit={handleSaveAttendance} style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr auto', gap: '10px', alignItems: 'end' }}>
                <div>
                  <label className="form-label">Session Name</label>
                  <input className="form-input" value={manualAtt.session_name} onChange={(e) => setManualAtt({ ...manualAtt, session_name: e.target.value })} required />
                </div>
                <div>
                  <label className="form-label">Total Registered</label>
                  <input type="number" min="0" className="form-input" value={manualAtt.total_registered} onChange={(e) => setManualAtt({ ...manualAtt, total_registered: e.target.value })} required />
                </div>
                <div>
                  <label className="form-label">Present Count</label>
                  <input type="number" min="0" className="form-input" value={manualAtt.present_count} onChange={(e) => setManualAtt({ ...manualAtt, present_count: e.target.value })} required />
                </div>
                <Button type="submit" variant="secondary" size="sm" disabled={savingManual}>Save Attendance</Button>
              </form>
            </CardBody>
          </Card>
        </div>
      ) : (
        <div style={{ display: 'grid', gap: '16px' }}>
          {/* Upload Panel */}
          <Card>
            <CardHeader
              title="Upload Event Files & Parse Content"
              subtitle="Supports .xlsx, .csv, .pdf, .docx, .jpg, .jpeg, .png (max 15 MB) • Stored per activity cleanly"
            />
            <CardBody>
              <form onSubmit={handleUpload} style={{ display: 'grid', gridTemplateColumns: '1fr 1.5fr 1.5fr auto', gap: '10px', alignItems: 'end' }}>
                <div>
                  <label className="form-label">Category</label>
                  <select className="form-input" value={uploadCat} onChange={(e) => setUploadCat(e.target.value)}>
                    {FILE_CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </div>
                <div>
                  <label className="form-label">Select File</label>
                  <input
                    type="file"
                    accept=".xlsx,.csv,.pdf,.docx,.jpg,.jpeg,.png,.txt"
                    className="form-input"
                    onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                    required
                  />
                </div>
                <div>
                  <label className="form-label">Caption / Notes (optional)</label>
                  <input
                    className="form-input"
                    placeholder="e.g. Inauguration photo or Day 1 sheet"
                    value={uploadCaption}
                    onChange={(e) => setUploadCaption(e.target.value)}
                  />
                </div>
                <Button type="submit" variant="primary" size="sm" icon={<Upload size={14} />} disabled={!uploadFile || uploading}>
                  {uploading ? 'Parsing...' : 'Upload & Parse'}
                </Button>
              </form>
            </CardBody>
          </Card>

          {/* Activity File Repository */}
          <Card>
            <CardHeader title={`Activity Repository (${docs.length} files)`} subtitle={`Documents attached exclusively to ${activity.id}`} />
            <CardBody>
              {loading && docs.length === 0 ? (
                <div style={{ padding: '20px', textAlign: 'center', color: 'var(--text-muted)' }}>Loading files...</div>
              ) : docs.length === 0 ? (
                <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-muted)' }}>
                  No files uploaded for this activity yet.
                </div>
              ) : (
                <div style={{ display: 'grid', gap: '10px' }}>
                  {docs.map((doc) => (
                    <div
                      key={doc.id}
                      style={{
                        padding: '12px 14px',
                        borderRadius: 'var(--radius-md)',
                        border: '1px solid var(--border-color)',
                        backgroundColor: 'var(--bg-surface-hover)',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        flexWrap: 'wrap',
                        gap: '12px',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                        {doc.is_image && photoUrls[doc.id] ? (
                          <img src={photoUrls[doc.id]} alt={doc.caption || doc.name} style={{ width: '52px', height: '42px', objectFit: 'cover', borderRadius: '6px', border: '1px solid var(--border-color)' }} />
                        ) : doc.file_ext === '.xlsx' || doc.file_ext === '.csv' ? (
                          <FileSpreadsheet size={22} color="#10B981" />
                        ) : doc.is_image ? (
                          <ImageIcon size={22} color="#F59E0B" />
                        ) : (
                          <FileCode size={22} color="#4F6EF7" />
                        )}
                        <div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                            <strong style={{ fontSize: '13px' }}>{doc.name}</strong>
                            <span className="badge" style={{ fontSize: '10.5px', backgroundColor: 'rgba(79,110,247,0.1)', color: '#4F6EF7' }}>{doc.category}</span>
                            <Badge status={doc.approval_status === 'Approved' ? 'approved' : doc.approval_status === 'Rejected' ? 'rejected' : 'pending'}>
                              {doc.approval_status}
                            </Badge>
                          </div>
                          <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '2px' }}>
                            {doc.size} • Extraction: {doc.extraction_status}
                            {doc.caption ? ` • Caption: "${doc.caption}"` : ''}
                          </div>
                        </div>
                      </div>

                      <div style={{ display: 'flex', gap: '6px' }}>
                        {doc.extraction_id && (
                          <Button variant="outline" size="xs" icon={<Eye size={13} />} onClick={() => handleOpenReview(doc.id)}>
                            Review Extraction
                          </Button>
                        )}
                        {doc.has_file && (
                          <Button variant="ghost" size="xs" icon={<Download size={13} />} onClick={() => eventDocsApi.downloadDocument(activity.id, doc.id, doc.name)}>
                            Download
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardBody>
          </Card>
        </div>
      )}

      {/* Extraction Review & Confirmation Modal */}
      <Modal
        isOpen={Boolean(reviewData)}
        onClose={() => setReviewData(null)}
        title={`Review Extracted Data: ${reviewData?.document?.name || ''}`}
        subtitle={reviewData ? `Parser: ${reviewData.parser_used} • Detected Type: ${reviewData.detected_entity_type}` : ''}
        maxWidth="760px"
        footer={
          reviewData && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%', flexWrap: 'wrap', gap: '8px' }}>
              <Button variant="ghost" size="sm" onClick={() => setReviewData(null)}>Close</Button>
              <div style={{ display: 'flex', gap: '8px' }}>
                <Button variant="outline" size="sm" icon={<XCircle size={14} />} disabled={deciding} onClick={() => handleApproveOrReject('reject')} style={{ color: '#EF4444' }}>
                  Reject Extraction
                </Button>
                <Button variant="primary" size="sm" icon={<CheckCircle2 size={14} />} disabled={deciding} onClick={() => handleApproveOrReject('approve')}>
                  {deciding ? 'Saving...' : reviewData.participant_match ? `Confirm & Import (${checkedUsns.size} Verified)` : 'Approve Extracted Data'}
                </Button>
              </div>
            </div>
          )
        }
      >
        {reviewData && (
          <div style={{ display: 'grid', gap: '12px', maxHeight: '65vh', overflowY: 'auto' }}>
            {/* Participant Matching UI if spreadsheet has USNs */}
            {reviewData.participant_match ? (
              <div style={{ display: 'grid', gap: '10px' }}>
                <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
                  <Badge status="approved">Valid Matched: {reviewData.participant_match.valid_count}</Badge>
                  <Badge status="pending">Duplicates Skipped: {reviewData.participant_match.duplicate_count}</Badge>
                  <Badge status="rejected">Unmatched USNs: {reviewData.participant_match.unmatched_count}</Badge>
                </div>

                {activity?.events?.length > 0 && (
                  <div>
                    <label className="form-label">Target Event Under {activity.title}</label>
                    <select className="form-input" value={selectedEventId} onChange={(e) => setSelectedEventId(e.target.value)}>
                      {activity.events.map((ev) => (
                        <option key={ev.id} value={ev.id}>{ev.name}</option>
                      ))}
                    </select>
                  </div>
                )}

                {reviewData.participant_match.valid?.length > 0 && (
                  <div style={{ border: '1px solid var(--border-color)', borderRadius: '8px', padding: '10px' }}>
                    <div style={{ fontWeight: 700, fontSize: '12.5px', marginBottom: '6px', color: '#065F46' }}>
                      Matched PostgreSQL Students Ready for SPREADSHEET_IMPORT
                    </div>
                    <div style={{ display: 'grid', gap: '6px', maxHeight: '180px', overflowY: 'auto', fontSize: '12px' }}>
                      {reviewData.participant_match.valid.map((v) => (
                        <label key={v.usn} style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <input
                            type="checkbox"
                            checked={checkedUsns.has(v.usn)}
                            onChange={(e) => {
                              const next = new Set(checkedUsns);
                              if (e.target.checked) next.add(v.usn);
                              else next.delete(v.usn);
                              setCheckedUsns(next);
                            }}
                          />
                          <span><strong>{v.usn}</strong> — {v.db_name} ({v.db_department})</span>
                          {v.mismatch_warning && <span style={{ color: '#D97706' }}>⚠ {v.mismatch_warning}</span>}
                        </label>
                      ))}
                    </div>
                  </div>
                )}

                {reviewData.participant_match.duplicate?.length > 0 && (
                  <div style={{ padding: '10px', borderRadius: '8px', backgroundColor: 'rgba(245,158,11,0.08)', fontSize: '12px', color: '#92400E' }}>
                    <strong>Duplicates Excluded ({reviewData.participant_match.duplicate.length}):</strong>{' '}
                    {reviewData.participant_match.duplicate.map((d) => `${d.usn || d.name} (${d.reason})`).slice(0, 8).join('; ')}
                  </div>
                )}

                {reviewData.participant_match.unmatched?.length > 0 && (
                  <div style={{ padding: '10px', borderRadius: '8px', backgroundColor: 'rgba(239,68,68,0.08)', fontSize: '12px', color: '#B91C1C' }}>
                    <strong>Unmatched USNs Blocked From Auto-Registration ({reviewData.participant_match.unmatched.length}):</strong>{' '}
                    {reviewData.participant_match.unmatched.map((u) => `${u.usn || 'No USN'} - ${u.name}`).slice(0, 8).join('; ')}
                  </div>
                )}
              </div>
            ) : (
              <div style={{ display: 'grid', gap: '10px', fontSize: '12.5px' }}>
                {reviewData.parsed?.ocr_note && (
                  <div style={{ padding: '10px', borderRadius: '8px', backgroundColor: 'rgba(245,158,11,0.1)', color: '#92400E' }}>
                    {reviewData.parsed.ocr_note}
                  </div>
                )}
                {reviewData.parsed?.width && (
                  <div>
                    <strong>Image Metadata:</strong> {reviewData.parsed.width}×{reviewData.parsed.height}px ({reviewData.parsed.format})
                    {Object.keys(reviewData.parsed.exif || {}).length > 0 && ` • EXIF: ${JSON.stringify(reviewData.parsed.exif)}`}
                  </div>
                )}
                <div>
                  <label className="form-label">Extracted Text / Summary (Review & Edit Before Approval)</label>
                  <textarea
                    className="form-input"
                    rows={6}
                    value={editedText}
                    onChange={(e) => setEditedText(e.target.value)}
                    placeholder="No machine-readable text found or enter verified notes..."
                  />
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};
