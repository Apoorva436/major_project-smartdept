import React, { useState, useEffect, useCallback } from 'react';
import {
  FileText,
  Download,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  Image as ImageIcon,
  Award,
} from 'lucide-react';
import { Card, CardHeader, CardBody } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { eventDocsApi } from '../../api/client';

const SECTION_LABELS = {
  overview: 'Introduction & Event Overview',
  objectives: 'Objectives',
  committee: 'Organizing Committee & Coordinators',
  events_schedule: 'Sub-Events & Schedule',
  participants: 'Verified Participants & Portal Registrations',
  attendance: 'Attendance Statistics',
  budget: 'Budget Allocation & Expenditure',
  feedback: 'Feedback Analysis',
  photographs: 'Selected Event Photographs',
  outcomes: 'Outcomes & Conclusion',
  documents_annexure: 'Supporting Documents & Approved Extractions',
};

export const EventReportBuilderTab = ({ activity }) => {
  const [reportType, setReportType] = useState('Complete Event Report');
  const [preview, setPreview] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [statusMsg, setStatusMsg] = useState('');

  // Editable report builder controls
  const [reportTitle, setReportTitle] = useState('');
  const [includedSections, setIncludedSections] = useState(new Set());
  const [editedSections, setEditedSections] = useState({});
  const [selectedPhotos, setSelectedPhotos] = useState(new Set());
  const [photoCaptions, setPhotoCaptions] = useState({});
  const [photoUrls, setPhotoUrls] = useState({});

  const loadPreviewAndHistory = useCallback(async () => {
    if (!activity?.id) return;
    setLoading(true);
    setErrorMsg('');
    try {
      const [prev, hist] = await Promise.all([
        eventDocsApi.getReportPreview(activity.id, reportType),
        eventDocsApi.listReports(activity.id),
      ]);
      setPreview(prev);
      setHistory(Array.isArray(hist) ? hist : []);
      setReportTitle(`${prev.activity.title} — ${reportType}`);
      setIncludedSections(new Set(prev.recommended_sections || []));
      setEditedSections(prev.editable_defaults || {});
      setSelectedPhotos(new Set((prev.photos || []).map((p) => p.id)));
      const caps = {};
      (prev.photos || []).forEach((p) => { caps[p.id] = p.caption || p.name; });
      setPhotoCaptions(caps);
    } catch (err) {
      setErrorMsg(err.message || 'Unable to load intelligent report preview.');
    } finally {
      setLoading(false);
    }
  }, [activity?.id, reportType]);

  useEffect(() => {
    loadPreviewAndHistory();
  }, [loadPreviewAndHistory]);

  useEffect(() => {
    let active = true;
    (preview?.photos || []).forEach(async (p) => {
      if (!photoUrls[p.id]) {
        const url = await eventDocsApi.fetchPhotoBlobUrl(activity.id, p.id).catch(() => null);
        if (active && url) {
          setPhotoUrls((prev) => ({ ...prev, [p.id]: url }));
        }
      }
    });
    return () => { active = false; };
  }, [preview?.photos, activity?.id]);

  const handleGenerateAndDownload = async () => {
    setGenerating(true);
    setErrorMsg('');
    setStatusMsg('');
    try {
      const created = await eventDocsApi.generateReport(activity.id, {
        report_type: reportType,
        title: reportTitle,
        included_sections: Array.from(includedSections),
        edited_sections: editedSections,
        selected_photo_ids: Array.from(selectedPhotos),
        photo_captions: photoCaptions,
      });
      await eventDocsApi.downloadReport(activity.id, created.id, created.report_code);
      setStatusMsg(`Generated & downloaded ${created.report_code} (${created.size}).`);
      const hist = await eventDocsApi.listReports(activity.id);
      setHistory(Array.isArray(hist) ? hist : []);
    } catch (err) {
      setErrorMsg(err.message || 'Failed to generate report.');
    } finally {
      setGenerating(false);
    }
  };

  if (loading && !preview) {
    return <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-muted)' }}>Analyzing PostgreSQL data for report...</div>;
  }

  const rTypes = preview?.available_report_types || [
    'Complete Event Report',
    'Participant Report',
    'Attendance Report',
    'Budget Report',
    'Feedback Report',
    'Activity Summary Report',
  ];

  return (
    <div style={{ display: 'grid', gap: '16px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' }}>
        <div>
          <h4 style={{ fontSize: '16px', fontWeight: 700, color: 'var(--text-primary)' }}>
            Intelligent Activity Report Builder
          </h4>
          <p style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
            Uses verified PostgreSQL registrations, spreadsheets, attendance, budget, feedback & selected photographs (no fabricated data)
          </p>
        </div>
        <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
          <select className="form-input" style={{ width: 'auto', fontSize: '12.5px' }} value={reportType} onChange={(e) => setReportType(e.target.value)}>
            {rTypes.map((rt) => <option key={rt} value={rt}>{rt}</option>)}
          </select>
          <Button variant="outline" size="xs" icon={<RefreshCw size={13} />} onClick={loadPreviewAndHistory}>Refresh Data</Button>
          <Button variant="primary" size="sm" icon={<Download size={14} />} onClick={handleGenerateAndDownload} disabled={generating}>
            {generating ? 'Building PDF...' : 'Generate & Download PDF'}
          </Button>
        </div>
      </div>

      {statusMsg && (
        <div style={{ padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.12)', color: '#065F46', fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <CheckCircle2 size={15} /> <span>{statusMsg}</span>
        </div>
      )}
      {errorMsg && (
        <div style={{ padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(239,68,68,0.12)', color: '#B91C1C', fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <AlertTriangle size={15} /> <span>{errorMsg}</span>
        </div>
      )}

      {/* Missing Data Transparency Alert */}
      {preview?.missing_sections?.length > 0 && (
        <div style={{ padding: '12px 14px', borderRadius: '8px', border: '1px solid rgba(245,158,11,0.35)', backgroundColor: 'rgba(245,158,11,0.08)', fontSize: '12.5px', color: '#92400E' }}>
          <strong>Missing / Unrecorded Sections Identified (Never Fabricated):</strong>{' '}
          {preview.missing_sections.join(' • ')}
        </div>
      )}

      {/* Live Source Summary Badges */}
      {preview && (
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <Badge status="scheduled">Portal Registrations: {preview.portal_registrations?.length ?? 0}</Badge>
          <Badge status="approved">Event Participants: {preview.event_participants?.length ?? 0}</Badge>
          <Badge status="ongoing">Attendance Sessions: {preview.attendance_sessions?.length ?? 0}</Badge>
          <Badge status="pending">Budget Items: {preview.budget_items?.length ?? 0}</Badge>
          <Badge status="completed">Feedback Reviews: {preview.feedback?.total_responses ?? 0}</Badge>
          <Badge status="approved">Uploaded Photos: {preview.photos?.length ?? 0}</Badge>
        </div>
      )}

      {/* Report Configuration & Editable Narrative */}
      <Card>
        <CardHeader title="Customize Sections & Narrative Before Export" subtitle="Include/exclude sections and edit prose cleanly" />
        <CardBody style={{ display: 'grid', gap: '12px' }}>
          <div>
            <label className="form-label">Report Title</label>
            <input className="form-input" value={reportTitle} onChange={(e) => setReportTitle(e.target.value)} />
          </div>

          <div>
            <label className="form-label">Included Report Sections</label>
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', marginTop: '4px' }}>
              {Object.entries(SECTION_LABELS).map(([key, label]) => (
                <label key={key} style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', fontSize: '12px', padding: '4px 8px', borderRadius: '6px', backgroundColor: 'var(--bg-surface-hover)', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={includedSections.has(key)}
                    onChange={(e) => {
                      const next = new Set(includedSections);
                      if (e.target.checked) next.add(key);
                      else next.delete(key);
                      setIncludedSections(next);
                    }}
                  />
                  <span>{label}</span>
                </label>
              ))}
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '10px' }}>
            <div>
              <label className="form-label">Introduction</label>
              <textarea className="form-input" rows={3} value={editedSections.introduction || ''} onChange={(e) => setEditedSections({ ...editedSections, introduction: e.target.value })} />
            </div>
            <div>
              <label className="form-label">Objectives</label>
              <textarea className="form-input" rows={3} value={editedSections.objectives || ''} onChange={(e) => setEditedSections({ ...editedSections, objectives: e.target.value })} />
            </div>
            <div>
              <label className="form-label">Organizing Committee</label>
              <textarea className="form-input" rows={3} value={editedSections.committee || ''} onChange={(e) => setEditedSections({ ...editedSections, committee: e.target.value })} />
            </div>
            <div>
              <label className="form-label">Outcomes & Conclusion</label>
              <textarea className="form-input" rows={3} value={editedSections.outcomes || ''} onChange={(e) => setEditedSections({ ...editedSections, outcomes: e.target.value })} />
            </div>
          </div>

          {/* Photo Selection with Captions */}
          {preview?.photos?.length > 0 && (
            <div>
              <label className="form-label">Select Uploaded Photographs & Edit Captions ({selectedPhotos.size} selected)</label>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '10px', marginTop: '6px' }}>
                {preview.photos.map((p) => (
                  <div key={p.id} style={{ padding: '10px', borderRadius: '8px', border: '1px solid var(--border-color)', backgroundColor: 'var(--bg-surface-hover)', display: 'grid', gap: '8px' }}>
                    <label style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '12px', fontWeight: 600 }}>
                      <input
                        type="checkbox"
                        checked={selectedPhotos.has(p.id)}
                        onChange={(e) => {
                          const next = new Set(selectedPhotos);
                          if (e.target.checked) next.add(p.id);
                          else next.delete(p.id);
                          setSelectedPhotos(next);
                        }}
                      />
                      <span>{p.name}</span>
                    </label>
                    {photoUrls[p.id] ? (
                      <img src={photoUrls[p.id]} alt={p.name} style={{ width: '100%', height: '110px', objectFit: 'cover', borderRadius: '6px' }} />
                    ) : (
                      <div style={{ height: '70px', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)' }}>
                        <ImageIcon size={20} />
                      </div>
                    )}
                    <input
                      className="form-input"
                      style={{ fontSize: '12px' }}
                      placeholder="Photo caption..."
                      value={photoCaptions[p.id] || ''}
                      onChange={(e) => setPhotoCaptions({ ...photoCaptions, [p.id]: e.target.value })}
                    />
                  </div>
                ))}
              </div>
            </div>
          )}
        </CardBody>
      </Card>

      {/* Report Generation History */}
      <Card>
        <CardHeader title={`Generated Report History (${history.length})`} subtitle="Persisted in PostgreSQL activity_reports table" />
        <CardBody>
          {history.length === 0 ? (
            <div style={{ fontSize: '12.5px', color: 'var(--text-muted)' }}>No reports generated via the builder yet for this activity.</div>
          ) : (
            <div style={{ display: 'grid', gap: '8px' }}>
              {history.map((r) => (
                <div key={r.id} style={{ padding: '10px 14px', borderRadius: '8px', border: '1px solid var(--border-color)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <Award size={14} color="#4F6EF7" />
                      <span>{r.title}</span>
                      <code>{r.report_code}</code>
                    </div>
                    <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                      {r.report_type} • Generated by {r.generated_by_email} • {r.generated_at ? new Date(r.generated_at).toLocaleString() : ''}
                    </div>
                  </div>
                  <Button variant="secondary" size="xs" icon={<Download size={13} />} onClick={() => eventDocsApi.downloadReport(activity.id, r.id, r.report_code)}>
                    Download PDF
                  </Button>
                </div>
              ))}
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
};
