import React, { useState, useEffect, useCallback } from 'react';
import { motion } from 'framer-motion';
import {
  Users,
  UserCheck,
  UserX,
  CheckCircle2,
  AlertTriangle,
  Search,
  Download,
  RefreshCw,
  ArrowLeft,
  Calendar,
  MapPin,
  Building2,
  Eye,
  ChevronLeft,
  ChevronRight,
  AlertCircle,
} from 'lucide-react';
import { Card, CardHeader, CardBody } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { Table } from '../ui/Table';
import { useAuth } from '../../contexts/AuthContext';
import { useDashboard } from '../../contexts/DashboardContext';
import { useSidebar } from '../../contexts/SidebarContext';
import { registrationsApi } from '../../api/client';

const STATUS_BADGE_MAP = {
  Open: 'scheduled',
  Full: 'pending',
  Closed: 'completed',
};

export const RegistrationMonitoringView = () => {
  const { user } = useAuth();
  const { registrationRevision } = useDashboard();
  const { setActiveNav } = useSidebar();

  const [summary, setSummary] = useState(null);
  const [activities, setActivities] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [statusMsg, setStatusMsg] = useState('');

  // Overview filters
  const [departmentFilter, setDepartmentFilter] = useState('ALL');
  const [regStatusFilter, setRegStatusFilter] = useState('ALL');
  const [activitySearch, setActivitySearch] = useState('');

  // Selected activity participant view state
  const [selectedActivityId, setSelectedActivityId] = useState(null);
  const [participantData, setParticipantData] = useState(null);
  const [partLoading, setPartLoading] = useState(false);
  const [partSearch, setPartSearch] = useState('');
  const [partStatusFilter, setPartStatusFilter] = useState('ALL');
  const [partYearFilter, setPartYearFilter] = useState('ALL');
  const [page, setPage] = useState(1);
  const [exporting, setExporting] = useState(false);

  const notify = (msg) => {
    setStatusMsg(msg);
    setTimeout(() => setStatusMsg(''), 3500);
  };

  const loadOverview = useCallback(async () => {
    if (!user || user.role === 'STUDENT') return;
    setLoading(true);
    setErrorMsg('');
    try {
      const deptParam = user.role === 'ADMIN' ? departmentFilter : null;
      const [sumRes, actRes] = await Promise.all([
        registrationsApi.getSummary(deptParam),
        registrationsApi.listActivities({
          departmentId: deptParam,
          status: regStatusFilter,
          search: activitySearch,
        }),
      ]);
      setSummary(sumRes);
      setActivities(Array.isArray(actRes) ? actRes : []);
    } catch (err) {
      setErrorMsg(err.message || 'Failed to load activity registrations.');
    } finally {
      setLoading(false);
    }
  }, [user, departmentFilter, regStatusFilter, activitySearch]);

  const loadParticipants = useCallback(async () => {
    if (!selectedActivityId || !user || user.role === 'STUDENT') return;
    setPartLoading(true);
    setErrorMsg('');
    try {
      const res = await registrationsApi.getParticipants(selectedActivityId, {
        status: partStatusFilter,
        search: partSearch,
        academicYear: partYearFilter,
        page,
        pageSize: 25,
      });
      setParticipantData(res);
    } catch (err) {
      setErrorMsg(err.message || 'Failed to load student participants.');
      if (err.status === 403 || err.status === 404) {
        setSelectedActivityId(null);
        setParticipantData(null);
      }
    } finally {
      setPartLoading(false);
    }
  }, [selectedActivityId, user, partStatusFilter, partSearch, partYearFilter, page]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview, registrationRevision]);

  useEffect(() => {
    loadParticipants();
  }, [loadParticipants, registrationRevision]);

  // Strict non-student check
  if (!user || user.role === 'STUDENT') {
    return (
      <Card>
        <CardBody>
          <div style={{ padding: '28px', textAlign: 'center' }}>
            <AlertCircle size={28} color="#EF4444" style={{ margin: '0 auto 10px' }} />
            <div style={{ fontWeight: 700, fontSize: '15px', marginBottom: '6px' }}>Restricted Portal Section</div>
            <div style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '14px' }}>
              Cross-student registration monitoring is restricted to authorized Faculty, HOD, and Admin accounts.
            </div>
            <Button variant="primary" size="sm" onClick={() => setActiveNav('my-registrations')}>
              Go to My Registrations
            </Button>
          </div>
        </CardBody>
      </Card>
    );
  }

  const roleMeta = {
    FACULTY: {
      title: 'My Coordinated Activity Registrations',
      subtitle: 'Live student registration lists, capacities & CSV exports for activities assigned to you',
      actionLabel: 'View Registrations',
    },
    HOD: {
      title: 'Department Activity Registrations',
      subtitle: 'Department-wide student registrations, utilization metrics & participant rosters',
      actionLabel: 'View Students',
    },
    ADMIN: {
      title: 'Institution-Wide Activity Registrations',
      subtitle: 'Centralized multi-department registration monitoring, seat counts & CSV exports',
      actionLabel: 'View Students',
    },
  }[user.role] || {
    title: 'Activity Registrations',
    subtitle: 'Role-scoped registration monitoring from PostgreSQL',
    actionLabel: 'View Students',
  };

  const handleExportSummary = async () => {
    setExporting(true);
    setErrorMsg('');
    try {
      await registrationsApi.downloadSummaryCsv({
        departmentId: user.role === 'ADMIN' ? departmentFilter : null,
        status: regStatusFilter,
      });
      notify('Registration summary CSV downloaded.');
    } catch (err) {
      setErrorMsg(err.message || 'CSV export failed.');
    } finally {
      setExporting(false);
    }
  };

  const handleExportParticipants = async () => {
    if (!selectedActivityId) return;
    setExporting(true);
    setErrorMsg('');
    try {
      await registrationsApi.downloadParticipantsCsv(selectedActivityId, {
        status: partStatusFilter,
        search: partSearch,
      });
      notify(`Participant CSV exported for ${selectedActivityId}.`);
    } catch (err) {
      setErrorMsg(err.message || 'Participant CSV export failed.');
    } finally {
      setExporting(false);
    }
  };

  // ── Selected Activity Participant Roster View ───────────────────
  if (selectedActivityId) {
    const actInfo = participantData?.activity;
    const participantColumns = [
      {
        key: 'registration_code',
        title: 'Reg. ID',
        render: (v) => <code style={{ fontSize: '11px', fontWeight: 700 }}>{v}</code>,
      },
      {
        key: 'student_name',
        title: 'Student Name',
        render: (v, row) => (
          <div>
            <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{v}</div>
            <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{row.email || '—'}</div>
          </div>
        ),
      },
      { key: 'usn', title: 'USN', render: (v) => <code>{v}</code> },
      { key: 'department', title: 'Department' },
      {
        key: 'academic_year',
        title: 'Year / Sem',
        render: (v, row) => <span>{v || '—'}{row.semester ? ` (${row.semester})` : ''}</span>,
      },
      {
        key: 'registered_at',
        title: 'Registered At',
        render: (v) => (
          <span style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
            {v ? new Date(v).toLocaleString() : '—'}
          </span>
        ),
      },
      {
        key: 'status',
        title: 'Status',
        render: (v) => (
          <Badge status={v === 'Registered' ? 'approved' : 'rejected'}>
            {v}
          </Badge>
        ),
      },
    ];

    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <Button
              variant="ghost"
              size="xs"
              icon={<ArrowLeft size={14} />}
              onClick={() => {
                setSelectedActivityId(null);
                setParticipantData(null);
                setPartSearch('');
                setPartStatusFilter('ALL');
                setPartYearFilter('ALL');
                setPage(1);
                loadOverview();
              }}
              style={{ marginBottom: '6px', paddingLeft: 0 }}
            >
              Back to Activity Registrations
            </Button>
            <h1 className="page-title">{actInfo?.title || selectedActivityId}</h1>
            <p className="page-subtitle">
              {actInfo
                ? `${actInfo.department} • Coordinator: ${actInfo.coordinator || '—'} • ${actInfo.date || 'TBA'} @ ${actInfo.venue || 'TBA'}`
                : 'Loading participant roster from PostgreSQL...'}
            </p>
          </div>
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <Button variant="outline" size="sm" icon={<RefreshCw size={14} />} onClick={loadParticipants}>
              Refresh
            </Button>
            <Button
              variant="primary"
              size="sm"
              icon={<Download size={14} />}
              onClick={handleExportParticipants}
              disabled={exporting}
            >
              {exporting ? 'Exporting...' : 'Export CSV'}
            </Button>
          </div>
        </div>

        {statusMsg && (
          <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.12)', color: '#065F46', fontSize: '13px' }}>
            {statusMsg}
          </div>
        )}
        {errorMsg && (
          <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(239,68,68,0.12)', color: '#B91C1C', fontSize: '13px' }}>
            {errorMsg}
          </div>
        )}

        {/* Activity Capacity KPI Strip */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '12px', marginBottom: '16px' }}>
          <Card>
            <CardBody style={{ padding: '12px 16px' }}>
              <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Registered Students</div>
              <div style={{ fontSize: '22px', fontWeight: 700, color: '#10B981', marginTop: '4px' }}>
                {participantData?.active_count ?? 0}
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '12px 16px' }}>
              <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Cancelled</div>
              <div style={{ fontSize: '22px', fontWeight: 700, color: '#EF4444', marginTop: '4px' }}>
                {participantData?.cancelled_count ?? 0}
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '12px 16px' }}>
              <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Max Capacity</div>
              <div style={{ fontSize: '22px', fontWeight: 700, color: '#4F6EF7', marginTop: '4px' }}>
                {actInfo?.max_participants > 0 ? actInfo.max_participants : 'Unlimited'}
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '12px 16px' }}>
              <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Available Seats</div>
              <div style={{ fontSize: '22px', fontWeight: 700, color: '#8B5CF6', marginTop: '4px' }}>
                {actInfo?.available_seats !== null && actInfo?.available_seats !== undefined ? actInfo.available_seats : 'Unlimited'}
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '12px 16px' }}>
              <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Reg. Status</div>
              <div style={{ marginTop: '8px' }}>
                <Badge status={STATUS_BADGE_MAP[actInfo?.registration_status] || 'scheduled'}>
                  {actInfo?.registration_status || 'Open'}
                </Badge>
              </div>
            </CardBody>
          </Card>
        </div>

        {/* Participant Search & Filter Bar */}
        <Card style={{ marginBottom: '16px' }}>
          <CardBody>
            <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr', gap: '10px', alignItems: 'center' }}>
              <div style={{ position: 'relative' }}>
                <Search size={15} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
                <input
                  type="text"
                  className="form-input"
                  style={{ paddingLeft: '32px' }}
                  placeholder="Search student name, USN, email, or Reg ID..."
                  value={partSearch}
                  onChange={(e) => {
                    setPartSearch(e.target.value);
                    setPage(1);
                  }}
                />
              </div>
              <select
                className="form-input"
                value={partStatusFilter}
                onChange={(e) => {
                  setPartStatusFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="ALL">All Statuses</option>
                <option value="Registered">Registered Only</option>
                <option value="Cancelled">Cancelled Only</option>
              </select>
              <select
                className="form-input"
                value={partYearFilter}
                onChange={(e) => {
                  setPartYearFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="ALL">All Years</option>
                <option value="1st Year">1st Year</option>
                <option value="2nd Year">2nd Year</option>
                <option value="3rd Year">3rd Year</option>
                <option value="4th Year">4th Year</option>
              </select>
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title={`Registered Participants (${participantData?.total ?? 0})`}
            subtitle={`Page ${participantData?.page ?? 1} of ${participantData?.total_pages ?? 1}`}
          />
          <CardBody style={{ padding: 0 }}>
            {partLoading && !participantData ? (
              <div style={{ padding: '28px', textAlign: 'center', color: 'var(--text-muted)' }}>
                Loading student registrations from PostgreSQL...
              </div>
            ) : (
              <Table
                columns={participantColumns}
                data={participantData?.items || []}
                keyField="id"
                emptyMessage="No student registrations found for this activity."
              />
            )}
          </CardBody>
        </Card>

        {participantData && participantData.total_pages > 1 && (
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px', alignItems: 'center', marginTop: '12px' }}>
            <Button
              variant="outline"
              size="xs"
              icon={<ChevronLeft size={14} />}
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Previous
            </Button>
            <span style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
              Page {participantData.page} of {participantData.total_pages}
            </span>
            <Button
              variant="outline"
              size="xs"
              disabled={page >= participantData.total_pages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next <ChevronRight size={14} />
            </Button>
          </div>
        )}
      </motion.div>
    );
  }

  // ── Main Activity-Wise Registration Monitoring View ───────────────
  const activityColumns = [
    {
      key: 'title',
      title: 'Activity',
      render: (val, row) => (
        <div>
          <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{val}</div>
          <div style={{ fontSize: '11px', color: 'var(--text-muted)', display: 'flex', gap: '10px', flexWrap: 'wrap', marginTop: '2px' }}>
            <span><Calendar size={10} style={{ display: 'inline', marginRight: '3px' }} />{row.date || 'TBA'}</span>
            <span><MapPin size={10} style={{ display: 'inline', marginRight: '3px' }} />{row.venue || 'TBA'}</span>
            <span>Lead: {row.coordinator}</span>
          </div>
        </div>
      ),
    },
    {
      key: 'department',
      title: 'Department',
      render: (val) => (
        <span style={{ fontSize: '12.5px', color: 'var(--text-secondary)' }}>{val}</span>
      ),
    },
    {
      key: 'registered_count',
      title: 'Registered',
      render: (val, row) => (
        <div>
          <span style={{ fontWeight: 700, color: '#10B981' }}>{val}</span>
          {row.cancelled_count > 0 && (
            <span style={{ fontSize: '11px', color: 'var(--text-muted)', marginLeft: '6px' }}>
              ({row.cancelled_count} cancelled)
            </span>
          )}
        </div>
      ),
    },
    {
      key: 'max_participants',
      title: 'Capacity',
      render: (val) => <span>{val > 0 ? val : 'Unlimited'}</span>,
    },
    {
      key: 'available_seats',
      title: 'Available Seats',
      render: (val) => <span>{val !== null && val !== undefined ? val : 'Unlimited'}</span>,
    },
    {
      key: 'registration_status',
      title: 'Status',
      render: (val) => (
        <Badge status={STATUS_BADGE_MAP[val] || 'scheduled'}>{val}</Badge>
      ),
    },
    {
      key: 'action',
      title: 'Action',
      render: (_, row) => (
        <Button
          variant="outline"
          size="xs"
          icon={<Eye size={13} />}
          onClick={(e) => {
            e.stopPropagation();
            setPage(1);
            setSelectedActivityId(row.activity_id);
          }}
        >
          {roleMeta.actionLabel}
        </Button>
      ),
    },
  ];

  const departments = summary?.departments || [];

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">{roleMeta.title}</h1>
          <p className="page-subtitle">{roleMeta.subtitle}</p>
        </div>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <Button variant="outline" size="sm" icon={<RefreshCw size={14} />} onClick={loadOverview}>
            Refresh
          </Button>
          <Button
            variant="secondary"
            size="sm"
            icon={<Download size={14} />}
            onClick={handleExportSummary}
            disabled={exporting}
          >
            {exporting ? 'Exporting...' : 'Export Summary CSV'}
          </Button>
        </div>
      </div>

      {statusMsg && (
        <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.12)', color: '#065F46', fontSize: '13px' }}>
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div style={{ marginBottom: '12px', padding: '10px 14px', borderRadius: '8px', backgroundColor: 'rgba(239,68,68,0.12)', color: '#B91C1C', fontSize: '13px' }}>
          {errorMsg}
        </div>
      )}

      {/* Summary KPI Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(175px, 1fr))', gap: '12px', marginBottom: '18px' }}>
        <Card>
          <CardBody style={{ padding: '14px 16px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Total Registrations</span>
              <Users size={15} color="#4F6EF7" />
            </div>
            <div style={{ fontSize: '24px', fontWeight: 700, color: '#4F6EF7', marginTop: '6px' }}>
              {summary?.total_registrations ?? 0}
            </div>
          </CardBody>
        </Card>
        <Card>
          <CardBody style={{ padding: '14px 16px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Active Registrations</span>
              <UserCheck size={15} color="#10B981" />
            </div>
            <div style={{ fontSize: '24px', fontWeight: 700, color: '#10B981', marginTop: '6px' }}>
              {summary?.active_registrations ?? 0}
            </div>
          </CardBody>
        </Card>
        <Card>
          <CardBody style={{ padding: '14px 16px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Cancelled</span>
              <UserX size={15} color="#EF4444" />
            </div>
            <div style={{ fontSize: '24px', fontWeight: 700, color: '#EF4444', marginTop: '6px' }}>
              {summary?.cancelled_registrations ?? 0}
            </div>
          </CardBody>
        </Card>
        <Card>
          <CardBody style={{ padding: '14px 16px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Currently Open</span>
              <CheckCircle2 size={15} color="#0EA5E9" />
            </div>
            <div style={{ fontSize: '24px', fontWeight: 700, color: '#0EA5E9', marginTop: '6px' }}>
              {summary?.activities_open ?? 0}
            </div>
          </CardBody>
        </Card>
        <Card>
          <CardBody style={{ padding: '14px 16px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>At Full Capacity</span>
              <AlertTriangle size={15} color="#F59E0B" />
            </div>
            <div style={{ fontSize: '24px', fontWeight: 700, color: '#F59E0B', marginTop: '6px' }}>
              {summary?.activities_full ?? 0}
            </div>
          </CardBody>
        </Card>
        <Card>
          <CardBody style={{ padding: '14px 16px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Capacity Utilization</span>
              <Building2 size={15} color="#8B5CF6" />
            </div>
            <div style={{ fontSize: '24px', fontWeight: 700, color: '#8B5CF6', marginTop: '6px' }}>
              {summary?.capacity_utilization_pct ?? 0}%
            </div>
          </CardBody>
        </Card>
      </div>

      {/* Filters */}
      <Card style={{ marginBottom: '16px' }}>
        <CardBody>
          <div style={{ display: 'grid', gridTemplateColumns: user.role === 'ADMIN' ? '2fr 1fr 1fr' : '2fr 1fr', gap: '10px', alignItems: 'center' }}>
            <div style={{ position: 'relative' }}>
              <Search size={15} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
              <input
                type="text"
                className="form-input"
                style={{ paddingLeft: '32px' }}
                placeholder="Search authorized activity by title, venue, or coordinator..."
                value={activitySearch}
                onChange={(e) => setActivitySearch(e.target.value)}
              />
            </div>

            {user.role === 'ADMIN' && (
              <select
                className="form-input"
                value={departmentFilter}
                onChange={(e) => setDepartmentFilter(e.target.value)}
              >
                <option value="ALL">All Departments</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
                ))}
              </select>
            )}

            <select
              className="form-input"
              value={regStatusFilter}
              onChange={(e) => setRegStatusFilter(e.target.value)}
            >
              <option value="ALL">All Registration Statuses</option>
              <option value="Open">Open</option>
              <option value="Full">Full</option>
              <option value="Closed">Closed</option>
            </select>
          </div>
        </CardBody>
      </Card>

      {/* Activity-Wise Registration Table */}
      <Card>
        <CardHeader
          title={`Authorized Activities (${activities.length})`}
          subtitle={`${summary?.activities_with_registrations ?? 0} with active student registrations • ${summary?.total_available_seats ?? 0} total seats remaining across capped events`}
        />
        <CardBody style={{ padding: 0 }}>
          {loading && activities.length === 0 ? (
            <div style={{ padding: '28px', textAlign: 'center', color: 'var(--text-muted)' }}>
              Loading registration metrics from PostgreSQL...
            </div>
          ) : (
            <Table
              columns={activityColumns}
              data={activities}
              keyField="activity_id"
              onRowClick={(row) => {
                setPage(1);
                setSelectedActivityId(row.activity_id);
              }}
              emptyMessage="No authorized activities found for your current filters."
            />
          )}
        </CardBody>
      </Card>
    </motion.div>
  );
};
