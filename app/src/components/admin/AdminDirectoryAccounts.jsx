import React, { useState, useEffect, useCallback } from 'react';
import {
  Users,
  GraduationCap,
  Briefcase,
  Mail,
  Upload,
  CheckCircle2,
  AlertTriangle,
  Search,
  RefreshCw,
  Edit3,
  Power,
} from 'lucide-react';
import { Card, CardHeader, CardBody } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { Table } from '../ui/Table';
import { Modal } from '../ui/Modal';
import { directoryAccountsApi } from '../../api/client';

export const AdminDirectoryAccounts = ({ onDirectoryChanged }) => {
  const [data, setData] = useState({ students: [], faculty: [], diagnostics: null });
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const [subTab, setSubTab] = useState('students'); // students | faculty | csv
  const [search, setSearch] = useState('');
  const [filterType, setFilterType] = useState('ALL');

  // Edit email modal
  const [editTarget, setEditTarget] = useState(null); // { kind: 'student'|'faculty', row }
  const [editEmail, setEditEmail] = useState('');
  const [editActive, setEditActive] = useState(true);
  const [saving, setSaving] = useState(false);

  // CSV Import state
  const [csvFile, setCsvFile] = useState(null);
  const [csvPreview, setCsvPreview] = useState(null);
  const [importing, setImporting] = useState(false);

  const loadDirectory = useCallback(async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const res = await directoryAccountsApi.list({ search, filterType });
      setData(res);
    } catch (err) {
      setErrorMsg(err.message || 'Failed to load student/faculty directory.');
    } finally {
      setLoading(false);
    }
  }, [search, filterType]);

  useEffect(() => {
    loadDirectory();
  }, [loadDirectory]);

  const notifyOk = (msg) => {
    setSuccessMsg(msg);
    setTimeout(() => setSuccessMsg(''), 4000);
  };

  const openEditModal = (kind, row) => {
    setEditTarget({ kind, row });
    setEditEmail(row.email || '');
    setEditActive(Boolean(row.is_active));
    setErrorMsg('');
  };

  const handleSaveMapping = async (e) => {
    e.preventDefault();
    if (!editTarget) return;
    setSaving(true);
    setErrorMsg('');
    try {
      const payload = {
        email: editEmail.trim() || null,
        is_active: editActive,
      };
      if (editTarget.kind === 'student') {
        await directoryAccountsApi.updateStudent(editTarget.row.id, payload);
      } else {
        await directoryAccountsApi.updateFaculty(editTarget.row.id, payload);
      }
      setEditTarget(null);
      notifyOk(`Updated ${editTarget.row.name} email & OTP eligibility in PostgreSQL.`);
      await loadDirectory();
      if (onDirectoryChanged) onDirectoryChanged();
    } catch (err) {
      setErrorMsg(err.message || 'Failed to save email mapping.');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async (kind, row) => {
    setErrorMsg('');
    try {
      if (kind === 'student') {
        await directoryAccountsApi.updateStudent(row.id, { is_active: !row.is_active });
      } else {
        await directoryAccountsApi.updateFaculty(row.id, { is_active: !row.is_active });
      }
      notifyOk(`${row.name} account ${!row.is_active ? 'activated' : 'deactivated'}.`);
      await loadDirectory();
      if (onDirectoryChanged) onDirectoryChanged();
    } catch (err) {
      setErrorMsg(err.message || 'Failed to update account status.');
    }
  };

  const handleCsvPreview = async () => {
    if (!csvFile) return;
    setImporting(true);
    setErrorMsg('');
    try {
      const preview = await directoryAccountsApi.importCsv(csvFile, true);
      setCsvPreview(preview);
    } catch (err) {
      setErrorMsg(err.message || 'CSV preview failed.');
    } finally {
      setImporting(false);
    }
  };

  const handleCsvApply = async () => {
    if (!csvFile) return;
    setImporting(true);
    setErrorMsg('');
    try {
      const applied = await directoryAccountsApi.importCsv(csvFile, false);
      setCsvPreview(applied);
      notifyOk(`Imported ${applied.valid_count} verified email mapping(s) into PostgreSQL.`);
      await loadDirectory();
      if (onDirectoryChanged) onDirectoryChanged();
    } catch (err) {
      setErrorMsg(err.message || 'CSV import failed.');
    } finally {
      setImporting(false);
    }
  };

  const diag = data.diagnostics || {};

  const studentCols = [
    { key: 'usn', title: 'USN', render: (v) => <code>{v}</code> },
    {
      key: 'name',
      title: 'Student Name',
      render: (v, r) => (
        <div>
          <div style={{ fontWeight: 600 }}>{v}</div>
          <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{r.department} • {r.academic_year || '—'}</div>
        </div>
      ),
    },
    {
      key: 'email',
      title: 'Registered Email',
      render: (v, r) => (
        <div>
          {v ? <span style={{ fontSize: '12.5px' }}>{v}</span> : <Badge status="pending">Missing Email</Badge>}
          {r.duplicate_email && <Badge status="rejected" style={{ marginLeft: '6px' }}>Duplicate</Badge>}
        </div>
      ),
    },
    {
      key: 'otp_eligible',
      title: 'OTP Login',
      render: (v, r) => (
        <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
          <Badge status={v ? 'approved' : 'completed'}>{v ? 'Eligible' : 'Not Eligible'}</Badge>
          {!r.is_active && <Badge status="rejected">Inactive</Badge>}
        </div>
      ),
    },
    {
      key: 'actions',
      title: 'Actions',
      render: (_, r) => (
        <div style={{ display: 'flex', gap: '6px' }}>
          <Button variant="outline" size="xs" icon={<Edit3 size={12} />} onClick={() => openEditModal('student', r)}>
            Map Email
          </Button>
          <Button
            variant="ghost"
            size="xs"
            icon={<Power size={12} />}
            onClick={() => handleToggleActive('student', r)}
            style={{ color: r.is_active ? '#EF4444' : '#10B981' }}
          >
            {r.is_active ? 'Deactivate' : 'Activate'}
          </Button>
        </div>
      ),
    },
  ];

  const facultyCols = [
    { key: 'employee_id', title: 'Faculty ID', render: (v) => <code>{v}</code> },
    {
      key: 'name',
      title: 'Faculty Name & Designation',
      render: (v, r) => (
        <div>
          <div style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: '6px' }}>
            <span>{v}</span>
            {r.is_hod && <Badge status="approved">HOD</Badge>}
          </div>
          <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{r.designation}</div>
        </div>
      ),
    },
    {
      key: 'email',
      title: 'Registered Email',
      render: (v, r) => (
        <div>
          {v ? <span style={{ fontSize: '12.5px' }}>{v}</span> : <Badge status="pending">Missing Email</Badge>}
          {r.duplicate_email && <Badge status="rejected" style={{ marginLeft: '6px' }}>Duplicate</Badge>}
        </div>
      ),
    },
    {
      key: 'otp_eligible',
      title: 'OTP Login',
      render: (v, r) => (
        <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
          <Badge status={v ? 'approved' : 'completed'}>{v ? 'Eligible' : 'Not Eligible'}</Badge>
          {!r.is_active && <Badge status="rejected">Inactive</Badge>}
        </div>
      ),
    },
    {
      key: 'actions',
      title: 'Actions',
      render: (_, r) => (
        <div style={{ display: 'flex', gap: '6px' }}>
          <Button variant="outline" size="xs" icon={<Edit3 size={12} />} onClick={() => openEditModal('faculty', r)}>
            Map Email
          </Button>
          <Button
            variant="ghost"
            size="xs"
            icon={<Power size={12} />}
            onClick={() => handleToggleActive('faculty', r)}
            style={{ color: r.is_active ? '#EF4444' : '#10B981' }}
          >
            {r.is_active ? 'Deactivate' : 'Activate'}
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div style={{ marginBottom: '24px' }}>
      {successMsg && (
        <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.12)', color: '#065F46', fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <CheckCircle2 size={15} /> <span>{successMsg}</span>
        </div>
      )}
      {errorMsg && (
        <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(239,68,68,0.12)', color: '#B91C1C', fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <AlertTriangle size={15} /> <span>{errorMsg}</span>
        </div>
      )}

      {/* Diagnostics Strip */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(175px, 1fr))', gap: '12px', marginBottom: '16px' }}>
        <Card>
          <CardBody style={{ padding: '12px 14px' }}>
            <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Students OTP Eligible</div>
            <div style={{ fontSize: '20px', fontWeight: 700, color: '#10B981', marginTop: '4px' }}>
              {diag.students_otp_eligible ?? 0} / {diag.students_total ?? 0}
            </div>
          </CardBody>
        </Card>
        <Card>
          <CardBody style={{ padding: '12px 14px' }}>
            <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Faculty OTP Eligible</div>
            <div style={{ fontSize: '20px', fontWeight: 700, color: '#4F6EF7', marginTop: '4px' }}>
              {diag.faculty_otp_eligible ?? 0} / {diag.faculty_total ?? 0}
            </div>
          </CardBody>
        </Card>
        <Card>
          <CardBody style={{ padding: '12px 14px' }}>
            <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Missing Emails</div>
            <div style={{ fontSize: '20px', fontWeight: 700, color: '#F59E0B', marginTop: '4px' }}>
              {(diag.students_missing_email ?? 0) + (diag.faculty_missing_email ?? 0)}
            </div>
          </CardBody>
        </Card>
        <Card>
          <CardBody style={{ padding: '12px 14px' }}>
            <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Duplicate / Inactive</div>
            <div style={{ fontSize: '20px', fontWeight: 700, color: '#EF4444', marginTop: '4px' }}>
              {(diag.duplicate_emails?.length ?? 0)} / {(diag.students_inactive ?? 0) + (diag.faculty_inactive ?? 0)}
            </div>
          </CardBody>
        </Card>
      </div>

      {/* Sub-navigation & Filters */}
      <Card style={{ marginBottom: '16px' }}>
        <CardBody>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '12px' }}>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <Button variant={subTab === 'students' ? 'primary' : 'outline'} size="xs" icon={<GraduationCap size={14} />} onClick={() => setSubTab('students')}>
                Students ({data.students.length})
              </Button>
              <Button variant={subTab === 'faculty' ? 'primary' : 'outline'} size="xs" icon={<Briefcase size={14} />} onClick={() => setSubTab('faculty')}>
                Faculty ({data.faculty.length})
              </Button>
              <Button variant={subTab === 'csv' ? 'primary' : 'outline'} size="xs" icon={<Upload size={14} />} onClick={() => setSubTab('csv')}>
                Bulk CSV Email Import
              </Button>
            </div>

            {subTab !== 'csv' && (
              <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                <div style={{ position: 'relative' }}>
                  <Search size={14} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
                  <input
                    type="text"
                    className="form-input"
                    style={{ paddingLeft: '30px', width: '220px', fontSize: '12px' }}
                    placeholder="Search name, USN, ID, email..."
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </div>
                <select
                  className="form-input"
                  style={{ width: 'auto', fontSize: '12px' }}
                  value={filterType}
                  onChange={(e) => setFilterType(e.target.value)}
                >
                  <option value="ALL">All Records</option>
                  <option value="OTP_ELIGIBLE">OTP Eligible Only</option>
                  <option value="MISSING_EMAIL">Missing Email</option>
                  <option value="DUPLICATE_EMAIL">Duplicate Emails</option>
                  <option value="INACTIVE">Deactivated</option>
                </select>
                <Button variant="ghost" size="xs" icon={<RefreshCw size={13} />} onClick={loadDirectory} />
              </div>
            )}
          </div>
        </CardBody>
      </Card>

      {subTab === 'students' && (
        <Card>
          <CardHeader title="Registered CSE & Department Student Roster" subtitle="Only mapped & active emails can request OTP login" />
          <CardBody style={{ padding: 0 }}>
            <Table columns={studentCols} data={data.students} keyField="id" emptyMessage={loading ? 'Loading...' : 'No student records match filters.'} />
          </CardBody>
        </Card>
      )}

      {subTab === 'faculty' && (
        <Card>
          <CardHeader title="Official Faculty & HOD Directory (FAC-CSE-001 to FAC-CSE-019)" subtitle="Role is enforced from PostgreSQL faculty.is_hod & users.role" />
          <CardBody style={{ padding: 0 }}>
            <Table columns={facultyCols} data={data.faculty} keyField="id" emptyMessage={loading ? 'Loading...' : 'No faculty records match filters.'} />
          </CardBody>
        </Card>
      )}

      {subTab === 'csv' && (
        <Card>
          <CardHeader
            title="Import Student & Faculty Email Mappings via CSV"
            subtitle="CSV columns supported: usn (or faculty_id / employee_id), email, type (optional: STUDENT/FACULTY)"
          />
          <CardBody>
            <div style={{ display: 'flex', gap: '12px', alignItems: 'center', flexWrap: 'wrap', marginBottom: '14px' }}>
              <input
                type="file"
                accept=".csv"
                onChange={(e) => {
                  setCsvFile(e.target.files?.[0] || null);
                  setCsvPreview(null);
                }}
              />
              <Button variant="outline" size="sm" onClick={handleCsvPreview} disabled={!csvFile || importing}>
                {importing ? 'Checking...' : 'Preview Validation (Dry Run)'}
              </Button>
              {csvPreview?.valid_count > 0 && csvPreview?.dry_run && (
                <Button variant="primary" size="sm" onClick={handleCsvApply} disabled={importing}>
                  Confirm & Apply {csvPreview.valid_count} Mappings
                </Button>
              )}
            </div>

            {csvPreview && (
              <div style={{ display: 'grid', gap: '10px', fontSize: '12.5px' }}>
                <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
                  <Badge status="approved">Valid: {csvPreview.valid_count}</Badge>
                  <Badge status="pending">Duplicates: {csvPreview.duplicate_count}</Badge>
                  <Badge status="rejected">Unmatched IDs: {csvPreview.unmatched_count}</Badge>
                  <Badge status="rejected">Format Errors: {csvPreview.error_count}</Badge>
                </div>
                {csvPreview.valid_updates?.length > 0 && (
                  <div style={{ padding: '10px', borderRadius: '8px', backgroundColor: 'var(--bg-surface-hover)' }}>
                    <strong>Ready to Map:</strong>
                    <ul style={{ margin: '6px 0 0 18px' }}>
                      {csvPreview.valid_updates.slice(0, 10).map((u, idx) => (
                        <li key={idx}>{u.identifier} ({u.name}) → {u.new_email}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {csvPreview.duplicates?.length > 0 && (
                  <div style={{ padding: '10px', borderRadius: '8px', backgroundColor: 'rgba(245,158,11,0.08)', color: '#92400E' }}>
                    <strong>Duplicates Rejected:</strong> {csvPreview.duplicates.map((d) => `${d.identifier} (${d.email})`).join(', ')}
                  </div>
                )}
                {csvPreview.unmatched?.length > 0 && (
                  <div style={{ padding: '10px', borderRadius: '8px', backgroundColor: 'rgba(239,68,68,0.08)', color: '#B91C1C' }}>
                    <strong>Unmatched Identifiers:</strong> {csvPreview.unmatched.map((u) => u.identifier).join(', ')}
                  </div>
                )}
              </div>
            )}
          </CardBody>
        </Card>
      )}

      {/* Email Mapping Modal */}
      <Modal
        isOpen={Boolean(editTarget)}
        onClose={() => setEditTarget(null)}
        title={`Map Email: ${editTarget?.row?.name || ''}`}
        subtitle={editTarget?.kind === 'student' ? `USN: ${editTarget?.row?.usn}` : `Faculty ID: ${editTarget?.row?.employee_id}`}
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px', width: '100%' }}>
            <Button variant="ghost" size="sm" onClick={() => setEditTarget(null)}>Cancel</Button>
            <Button variant="primary" size="sm" onClick={handleSaveMapping} disabled={saving}>
              {saving ? 'Saving...' : 'Save Mapping'}
            </Button>
          </div>
        }
      >
        <form onSubmit={handleSaveMapping} style={{ display: 'grid', gap: '12px' }}>
          <div>
            <label className="form-label">Registered Email Address</label>
            <input
              type="email"
              className="form-input"
              placeholder="name@domain.com"
              value={editEmail}
              onChange={(e) => setEditEmail(e.target.value)}
              required
            />
          </div>
          <label style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '13px', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={editActive}
              onChange={(e) => setEditActive(e.target.checked)}
            />
            <span>Account Active (eligible for OTP authentication)</span>
          </label>
        </form>
      </Modal>
    </div>
  );
};
