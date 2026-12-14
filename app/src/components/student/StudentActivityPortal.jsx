import React, { useState, useEffect, useCallback } from 'react';
import { motion } from 'framer-motion';
import {
  Calendar,
  Clock,
  MapPin,
  Users,
  UserCheck,
  Building2,
  Award,
  CheckCircle2,
  AlertCircle,
  Search,
  RefreshCw,
  Compass,
  ClipboardCheck,
  XCircle,
  Eye,
} from 'lucide-react';
import { Card, CardHeader, CardBody } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { Modal } from '../ui/Modal';
import { useAuth } from '../../contexts/AuthContext';
import { useDashboard } from '../../contexts/DashboardContext';
import { useSidebar } from '../../contexts/SidebarContext';
import { studentApi } from '../../api/client';

const getRegBadgeProps = (act) => {
  if (act.is_registered) return { status: 'approved', label: 'Registered' };
  if (act.registration_status === 'Full') return { status: 'pending', label: 'Full' };
  if (act.registration_status === 'Closed') return { status: 'completed', label: 'Closed' };
  return { status: 'scheduled', label: 'Open' };
};

export const StudentActivityPortal = ({ mode = 'explore' }) => {
  const { user, isAuthenticated } = useAuth();
  const { refreshDashboard, refreshUnreadCount, bumpRegistrationRevision } = useDashboard();
  const { setActiveNav } = useSidebar();

  const [profile, setProfile] = useState(null);
  const [activities, setActivities] = useState([]);
  const [registrations, setRegistrations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const [searchQuery, setSearchQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');

  const [selectedActivity, setSelectedActivity] = useState(null);
  const [selectedRegistration, setSelectedRegistration] = useState(null);
  const [submittingId, setSubmittingId] = useState(null);

  const loadData = useCallback(async () => {
    if (!isAuthenticated || user?.role !== 'STUDENT') return;
    setLoading(true);
    setErrorMsg('');
    try {
      const [profData, actData, regData] = await Promise.all([
        studentApi.getProfile(),
        studentApi.listActivities(true),
        studentApi.myRegistrations(),
      ]);
      setProfile(profData);
      setActivities(Array.isArray(actData) ? actData : []);
      setRegistrations(Array.isArray(regData) ? regData : []);
    } catch (err) {
      setErrorMsg(err.message || 'Unable to load student activity data from PostgreSQL.');
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated, user?.role]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Strict student-only guard in UI (matches backend require_roles(UserRole.STUDENT))
  if (user?.role !== 'STUDENT') {
    return (
      <Card>
        <CardBody>
          <div style={{ padding: '28px', textAlign: 'center' }}>
            <AlertCircle size={28} color="#EF4444" style={{ margin: '0 auto 10px' }} />
            <div style={{ fontWeight: 700, fontSize: '15px', marginBottom: '6px' }}>Student Portal Only</div>
            <div style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '14px' }}>
              Activity registration is exclusively available to authenticated Student accounts.
            </div>
            <Button variant="primary" size="sm" onClick={() => setActiveNav('dashboard')}>
              Return to Dashboard
            </Button>
          </div>
        </CardBody>
      </Card>
    );
  }

  const handleOpenActivity = async (act) => {
    setErrorMsg('');
    setSelectedActivity(act);
    try {
      const fresh = await studentApi.getActivity(act.id);
      setSelectedActivity(fresh);
    } catch {
      // Keep card snapshot if transient fetch fails
    }
  };

  const handleRegister = async (act) => {
    if (!isAuthenticated) {
      setErrorMsg('Please sign in as a student before registering.');
      return;
    }
    setSubmittingId(act.id);
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const createdReg = await studentApi.register(act.id);
      setSuccessMsg(
        `Registered for "${createdReg.activity_title}"! Confirmation ID: ${createdReg.registration_code}.`
      );
      await loadData();
      const refreshedDetail = await studentApi.getActivity(act.id).catch(() => null);
      if (refreshedDetail) setSelectedActivity(refreshedDetail);
      bumpRegistrationRevision();
      await Promise.all([refreshDashboard(), refreshUnreadCount()]);
    } catch (err) {
      setErrorMsg(err.message || 'Registration failed.');
    } finally {
      setSubmittingId(null);
    }
  };

  const handleCancelRegistration = async (activityId, activityTitle) => {
    setSubmittingId(activityId);
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const cancelled = await studentApi.cancelRegistration(activityId);
      setSuccessMsg(
        `Registration (${cancelled.registration_code}) for "${activityTitle}" has been cancelled.`
      );
      await loadData();
      if (selectedActivity?.id === activityId) {
        const refreshedDetail = await studentApi.getActivity(activityId).catch(() => null);
        if (refreshedDetail) setSelectedActivity(refreshedDetail);
      }
      if (selectedRegistration?.activity_id === activityId) {
        setSelectedRegistration(cancelled);
      }
      bumpRegistrationRevision();
      await Promise.all([refreshDashboard(), refreshUnreadCount()]);
    } catch (err) {
      setErrorMsg(err.message || 'Unable to cancel registration.');
    } finally {
      setSubmittingId(null);
    }
  };

  const activeRegistrations = registrations.filter((r) => r.status === 'Registered');
  const openCount = activities.filter((a) => a.registration_status === 'Open').length;
  const categories = ['ALL', ...Array.from(new Set(activities.map((a) => a.category).filter(Boolean)))];

  const filteredActivities = activities.filter((act) => {
    const q = searchQuery.trim().toLowerCase();
    const matchesSearch =
      !q ||
      (act.title || '').toLowerCase().includes(q) ||
      (act.description || '').toLowerCase().includes(q) ||
      (act.venue || '').toLowerCase().includes(q) ||
      (act.coordinator || '').toLowerCase().includes(q);
    const matchesCat = categoryFilter === 'ALL' || act.category === categoryFilter;
    const matchesStatus =
      statusFilter === 'ALL' ||
      (statusFilter === 'REGISTERED' && act.is_registered) ||
      (statusFilter === 'OPEN' && act.registration_status === 'Open' && !act.is_registered) ||
      (statusFilter === 'FULL' && act.registration_status === 'Full') ||
      (statusFilter === 'CLOSED' && act.registration_status === 'Closed');
    return matchesSearch && matchesCat && matchesStatus;
  });

  // ── Render My Registrations Mode ─────────────────────────
  if (mode === 'registrations') {
    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
        <div className="page-header">
          <div className="page-title-group">
            <h1 className="page-title">My Registrations</h1>
            <p className="page-subtitle">
              {profile ? `${profile.name} (${profile.usn}) • ${profile.department}` : 'Your persistent activity registrations in PostgreSQL'}
            </p>
          </div>
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <Button variant="outline" size="sm" icon={<RefreshCw size={14} />} onClick={loadData}>
              Refresh
            </Button>
            <Button variant="primary" size="sm" icon={<Compass size={14} />} onClick={() => setActiveNav('explore-activities')}>
              Explore Activities
            </Button>
          </div>
        </div>

        {successMsg && (
          <div style={{ marginBottom: '14px', padding: '12px 16px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.12)', color: '#065F46', fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <CheckCircle2 size={16} /> <span>{successMsg}</span>
          </div>
        )}
        {errorMsg && (
          <div style={{ marginBottom: '14px', padding: '12px 16px', borderRadius: '8px', backgroundColor: 'rgba(239,68,68,0.12)', color: '#B91C1C', fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <AlertCircle size={16} /> <span>{errorMsg}</span>
          </div>
        )}

        {loading && registrations.length === 0 ? (
          <Card><CardBody><div style={{ padding: '28px', textAlign: 'center', color: 'var(--text-muted)' }}>Loading your registrations from PostgreSQL...</div></CardBody></Card>
        ) : registrations.length === 0 ? (
          <Card>
            <CardBody>
              <div style={{ padding: '36px', textAlign: 'center' }}>
                <ClipboardCheck size={34} color="#4F6EF7" style={{ margin: '0 auto 10px' }} />
                <div style={{ fontWeight: 700, fontSize: '15px', marginBottom: '6px' }}>No Activity Registrations Yet</div>
                <div style={{ fontSize: '13px', color: 'var(--text-muted)', marginBottom: '16px' }}>
                  Browse eligible department activities to reserve your seat and earn activity points.
                </div>
                <Button variant="primary" size="sm" onClick={() => setActiveNav('explore-activities')}>
                  Explore Available Activities
                </Button>
              </div>
            </CardBody>
          </Card>
        ) : (
          <div style={{ display: 'grid', gap: '14px' }}>
            {registrations.map((reg) => (
              <Card
                key={reg.id}
                style={{
                  borderLeft: reg.status === 'Registered' ? '4px solid #10B981' : '4px solid #94A3B8',
                  opacity: reg.status === 'Cancelled' ? 0.78 : 1,
                }}
              >
                <CardBody>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '12px', flexWrap: 'wrap' }}>
                    <div style={{ flex: 1, minWidth: '240px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginBottom: '6px' }}>
                        <code style={{ fontSize: '11px', fontWeight: 700 }}>{reg.registration_code}</code>
                        <Badge status={reg.status === 'Registered' ? 'approved' : 'rejected'}>
                          {reg.status}
                        </Badge>
                        <span className="badge" style={{ fontSize: '11px', backgroundColor: 'rgba(79,110,247,0.1)', color: '#4F6EF7' }}>
                          {reg.activity_category}
                        </span>
                        <span style={{ fontSize: '11px', fontWeight: 600, color: '#10B981' }}>
                          +{reg.points_value} pts
                        </span>
                      </div>

                      <h3 style={{ fontSize: '16px', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '8px' }}>
                        {reg.activity_title}
                      </h3>

                      <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap', fontSize: '12px', color: 'var(--text-secondary)' }}>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                          <Calendar size={13} /> {reg.activity_date || 'Date TBA'}
                          {(reg.start_time || reg.end_time) ? ` • ${reg.start_time || ''}–${reg.end_time || ''}` : ''}
                        </span>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                          <MapPin size={13} /> {reg.venue || 'Venue TBA'}
                        </span>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                          <Clock size={13} /> Registered: {new Date(reg.registered_at).toLocaleString()}
                        </span>
                      </div>
                    </div>

                    <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                      <Button variant="outline" size="xs" icon={<Eye size={13} />} onClick={() => setSelectedRegistration(reg)}>
                        View Details
                      </Button>
                      {reg.can_cancel && (
                        <Button
                          variant="ghost"
                          size="xs"
                          icon={<XCircle size={13} />}
                          disabled={submittingId === reg.activity_id}
                          onClick={() => handleCancelRegistration(reg.activity_id, reg.activity_title)}
                          style={{ color: '#EF4444' }}
                        >
                          {submittingId === reg.activity_id ? 'Cancelling...' : 'Cancel Registration'}
                        </Button>
                      )}
                    </div>
                  </div>
                </CardBody>
              </Card>
            ))}
          </div>
        )}

        {/* Registration Receipt / Details Modal */}
        <Modal
          isOpen={Boolean(selectedRegistration)}
          onClose={() => setSelectedRegistration(null)}
          title={selectedRegistration?.activity_title || 'Registration Details'}
          subtitle={selectedRegistration ? `Confirmation ID: ${selectedRegistration.registration_code}` : ''}
          maxWidth="600px"
          footer={
            <div style={{ display: 'flex', justifyContent: 'space-between', width: '100%', gap: '8px' }}>
              {selectedRegistration?.can_cancel ? (
                <Button
                  variant="outline"
                  size="sm"
                  disabled={submittingId === selectedRegistration.activity_id}
                  onClick={() => handleCancelRegistration(selectedRegistration.activity_id, selectedRegistration.activity_title)}
                  style={{ color: '#EF4444', borderColor: 'rgba(239,68,68,0.35)' }}
                >
                  Cancel Registration
                </Button>
              ) : <span />}
              <Button variant="secondary" size="sm" onClick={() => setSelectedRegistration(null)}>
                Close
              </Button>
            </div>
          }
        >
          {selectedRegistration && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', fontSize: '13px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '10px 12px', borderRadius: '8px', backgroundColor: 'var(--bg-surface-hover)' }}>
                <span style={{ fontWeight: 600 }}>Registration Status</span>
                <Badge status={selectedRegistration.status === 'Registered' ? 'approved' : 'rejected'}>
                  {selectedRegistration.status}
                </Badge>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px' }}>
                <div><strong>Student Name:</strong> {selectedRegistration.student_name}</div>
                <div><strong>USN:</strong> {selectedRegistration.student_usn}</div>
                <div><strong>Department:</strong> {selectedRegistration.student_department}</div>
                <div><strong>Academic Year:</strong> {selectedRegistration.student_academic_year || '—'}</div>
                <div><strong>Date & Time:</strong> {selectedRegistration.activity_date} {selectedRegistration.start_time ? `(${selectedRegistration.start_time} - ${selectedRegistration.end_time})` : ''}</div>
                <div><strong>Venue:</strong> {selectedRegistration.venue || 'TBA'}</div>
                <div><strong>Coordinator:</strong> {selectedRegistration.coordinator || 'Department Coordinator'}</div>
                <div><strong>Registered On:</strong> {new Date(selectedRegistration.registered_at).toLocaleString()}</div>
              </div>
              {selectedRegistration.activity_description && (
                <div style={{ padding: '10px 12px', borderRadius: '8px', backgroundColor: 'var(--bg-surface-hover)', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                  {selectedRegistration.activity_description}
                </div>
              )}
            </div>
          )}
        </Modal>
      </motion.div>
    );
  }

  // ── Render Explore Activities Mode ───────────────────────
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">Explore Activities</h1>
          <p className="page-subtitle">
            {profile
              ? `Eligible published activities for ${profile.name} (${profile.usn} • ${profile.academic_year || 'Student'}, ${profile.department})`
              : 'Browse and register for published department activities'}
          </p>
        </div>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <Button variant="outline" size="sm" icon={<RefreshCw size={14} />} onClick={loadData}>
            Refresh
          </Button>
          <Button variant="secondary" size="sm" icon={<ClipboardCheck size={14} />} onClick={() => setActiveNav('my-registrations')}>
            My Registrations ({activeRegistrations.length})
          </Button>
        </div>
      </div>

      {successMsg && (
        <div style={{ marginBottom: '14px', padding: '12px 16px', borderRadius: '8px', backgroundColor: 'rgba(16,185,129,0.12)', color: '#065F46', fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <CheckCircle2 size={16} /> <span>{successMsg}</span>
        </div>
      )}
      {errorMsg && (
        <div style={{ marginBottom: '14px', padding: '12px 16px', borderRadius: '8px', backgroundColor: 'rgba(239,68,68,0.12)', color: '#B91C1C', fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <AlertCircle size={16} /> <span>{errorMsg}</span>
        </div>
      )}

      {/* Summary Strip */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '12px', marginBottom: '16px' }}>
        <Card>
          <CardBody style={{ padding: '12px 16px' }}>
            <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Eligible Activities</div>
            <div style={{ fontSize: '22px', fontWeight: 700, color: '#4F6EF7', marginTop: '4px' }}>{activities.length}</div>
          </CardBody>
        </Card>
        <Card>
          <CardBody style={{ padding: '12px 16px' }}>
            <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Open Now</div>
            <div style={{ fontSize: '22px', fontWeight: 700, color: '#10B981', marginTop: '4px' }}>{openCount}</div>
          </CardBody>
        </Card>
        <Card>
          <CardBody style={{ padding: '12px 16px' }}>
            <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>Your Registrations</div>
            <div style={{ fontSize: '22px', fontWeight: 700, color: '#8B5CF6', marginTop: '4px' }}>{activeRegistrations.length}</div>
          </CardBody>
        </Card>
      </div>

      {/* Filters */}
      <Card style={{ marginBottom: '18px' }}>
        <CardBody>
          <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr', gap: '10px', alignItems: 'center' }}>
            <div style={{ position: 'relative' }}>
              <Search size={15} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
              <input
                type="text"
                className="form-input"
                style={{ paddingLeft: '32px' }}
                placeholder="Search activity, venue, or coordinator..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
            <select
              className="form-input"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
            >
              {categories.map((c) => (
                <option key={c} value={c}>{c === 'ALL' ? 'All Categories' : c}</option>
              ))}
            </select>
            <select
              className="form-input"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="ALL">All Statuses</option>
              <option value="OPEN">Open for Registration</option>
              <option value="REGISTERED">Already Registered</option>
              <option value="FULL">Full</option>
              <option value="CLOSED">Closed</option>
            </select>
          </div>
        </CardBody>
      </Card>

      {/* Cards Grid */}
      {loading && activities.length === 0 ? (
        <Card><CardBody><div style={{ padding: '32px', textAlign: 'center', color: 'var(--text-muted)' }}>Loading available activities from PostgreSQL...</div></CardBody></Card>
      ) : filteredActivities.length === 0 ? (
        <Card>
          <CardBody>
            <div style={{ padding: '36px', textAlign: 'center' }}>
              <Compass size={32} color="#94A3B8" style={{ margin: '0 auto 10px' }} />
              <div style={{ fontWeight: 700, fontSize: '15px' }}>No Matching Activities Found</div>
              <div style={{ fontSize: '13px', color: 'var(--text-muted)', marginTop: '4px' }}>
                Try clearing filters or check back when the department publishes new events.
              </div>
            </div>
          </CardBody>
        </Card>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(330px, 1fr))', gap: '16px' }}>
          {filteredActivities.map((act) => {
            const badgeProps = getRegBadgeProps(act);
            const hasCap = act.max_participants > 0;
            return (
              <Card
                key={act.id}
                style={{
                  cursor: 'pointer',
                  borderTop: act.is_registered ? '3px solid #10B981' : act.registration_status === 'Open' ? '3px solid #4F6EF7' : undefined,
                  display: 'flex',
                  flexDirection: 'column',
                }}
              >
                <CardBody style={{ display: 'flex', flexDirection: 'column', flex: 1, justifyContent: 'space-between', gap: '12px' }}>
                  <div onClick={() => handleOpenActivity(act)}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', marginBottom: '8px', flexWrap: 'wrap' }}>
                      <span className="badge" style={{ fontSize: '11px', backgroundColor: 'rgba(79,110,247,0.1)', color: '#4F6EF7' }}>
                        {act.category}
                      </span>
                      <Badge status={badgeProps.status}>{badgeProps.label}</Badge>
                    </div>

                    <h3 style={{ fontSize: '16px', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '6px' }}>
                      {act.title}
                    </h3>

                    <p style={{ fontSize: '12.5px', color: 'var(--text-secondary)', lineHeight: 1.45, marginBottom: '12px' }}>
                      {(act.description || 'Department activity open for eligible students.').slice(0, 140)}
                      {(act.description || '').length > 140 ? '...' : ''}
                    </p>

                    <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '12px', color: 'var(--text-secondary)' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <Calendar size={13} color="#4F6EF7" />
                        <span>{act.date || 'TBA'}{(act.start_time || act.end_time) ? ` • ${act.start_time || ''} - ${act.end_time || ''}` : ''}</span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <MapPin size={13} color="#10B981" />
                        <span>{act.venue || 'TBA'}</span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <Building2 size={13} color="#8B5CF6" />
                        <span>{act.department}</span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <UserCheck size={13} color="#F59E0B" />
                        <span>Coordinator: {act.coordinator || 'CSE Faculty'}</span>
                      </div>
                      {act.registration_deadline && (
                        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                          <Clock size={13} color="#EF4444" />
                          <span>Deadline: {new Date(act.registration_deadline).toLocaleString()}</span>
                        </div>
                      )}
                      {hasCap && (
                        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                          <Users size={13} color="#0EA5E9" />
                          <span>
                            {act.available_seats} seats left ({act.enrolled_count}/{act.max_participants} enrolled)
                          </span>
                        </div>
                      )}
                    </div>
                  </div>

                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: '10px', borderTop: '1px solid var(--border-color-subtle)', gap: '8px' }}>
                    <span style={{ fontSize: '12px', fontWeight: 600, color: '#10B981', display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                      <Award size={13} /> +{act.points_value} pts
                    </span>

                    {act.is_registered ? (
                      <Button variant="secondary" size="xs" icon={<CheckCircle2 size={13} color="#10B981" />} onClick={() => handleOpenActivity(act)}>
                        Registered
                      </Button>
                    ) : (
                      <Button
                        variant={act.can_register ? 'primary' : 'outline'}
                        size="xs"
                        onClick={() => handleOpenActivity(act)}
                      >
                        {act.can_register ? 'View & Register' : 'View Details'}
                      </Button>
                    )}
                  </div>
                </CardBody>
              </Card>
            );
          })}
        </div>
      )}

      {/* Activity Details & One-Click Registration Modal */}
      <Modal
        isOpen={Boolean(selectedActivity)}
        onClose={() => setSelectedActivity(null)}
        title={selectedActivity?.title || 'Activity Details'}
        subtitle={selectedActivity ? `${selectedActivity.category} • ${selectedActivity.department}` : ''}
        maxWidth="660px"
        footer={
          selectedActivity && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%', flexWrap: 'wrap', gap: '10px' }}>
              <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                {selectedActivity.is_registered
                  ? `Registered (${selectedActivity.my_registration_code})`
                  : selectedActivity.can_register
                  ? 'Authenticated student account ready for instant registration'
                  : (selectedActivity.cannot_register_reason || 'Registration unavailable')}
              </div>

              <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                <Button variant="ghost" size="sm" onClick={() => setSelectedActivity(null)}>
                  Close
                </Button>

                {selectedActivity.is_registered ? (
                  <>
                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '6px',
                        padding: '6px 12px',
                        borderRadius: 'var(--radius-md)',
                        backgroundColor: 'rgba(16, 185, 129, 0.14)',
                        color: '#065F46',
                        fontWeight: 700,
                        fontSize: '13px',
                      }}
                    >
                      <CheckCircle2 size={15} /> Registered
                    </span>
                    {selectedActivity.can_cancel && (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={submittingId === selectedActivity.id}
                        onClick={() => handleCancelRegistration(selectedActivity.id, selectedActivity.title)}
                        style={{ color: '#EF4444', borderColor: 'rgba(239,68,68,0.35)' }}
                      >
                        {submittingId === selectedActivity.id ? 'Cancelling...' : 'Cancel Registration'}
                      </Button>
                    )}
                  </>
                ) : (
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={!selectedActivity.can_register || submittingId === selectedActivity.id}
                    onClick={() => handleRegister(selectedActivity)}
                  >
                    {submittingId === selectedActivity.id
                      ? 'Registering...'
                      : selectedActivity.can_register
                      ? 'Register Now'
                      : selectedActivity.registration_status}
                  </Button>
                )}
              </div>
            </div>
          )
        }
      >
        {selectedActivity && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
            {selectedActivity.description && (
              <p style={{ fontSize: '13px', color: 'var(--text-secondary)', lineHeight: 1.55 }}>
                {selectedActivity.description}
              </p>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '10px', fontSize: '12.5px' }}>
              <div><strong>Date & Time:</strong> {selectedActivity.date || 'TBA'} {selectedActivity.start_time ? `(${selectedActivity.start_time} - ${selectedActivity.end_time})` : ''}</div>
              <div><strong>Venue:</strong> {selectedActivity.venue || 'TBA'}</div>
              <div><strong>Department:</strong> {selectedActivity.department}</div>
              <div><strong>Coordinator:</strong> {selectedActivity.coordinator || 'Department Faculty'}</div>
              <div><strong>Status:</strong> {selectedActivity.status} ({selectedActivity.registration_status})</div>
              <div>
                <strong>Capacity:</strong>{' '}
                {selectedActivity.max_participants > 0
                  ? `${selectedActivity.available_seats} available (${selectedActivity.enrolled_count}/${selectedActivity.max_participants})`
                  : 'Unlimited'}
              </div>
              {selectedActivity.registration_deadline && (
                <div><strong>Registration Deadline:</strong> {new Date(selectedActivity.registration_deadline).toLocaleString()}</div>
              )}
              <div><strong>Activity Points:</strong> +{selectedActivity.points_value} pts</div>
            </div>

            {(selectedActivity.eligibility || selectedActivity.target_students) && (
              <div style={{ padding: '10px 12px', borderRadius: '8px', backgroundColor: 'var(--bg-surface-hover)', fontSize: '12.5px' }}>
                <strong>Eligibility: </strong>
                <span style={{ color: 'var(--text-secondary)' }}>
                  {selectedActivity.eligibility || selectedActivity.target_students}
                </span>
              </div>
            )}

            {/* Authenticated Student Profile Summary (zero manual form entry) */}
            {profile && (
              <div style={{ padding: '12px', borderRadius: '8px', border: '1px solid rgba(79, 110, 247, 0.25)', backgroundColor: 'rgba(79, 110, 247, 0.05)', fontSize: '12px' }}>
                <div style={{ fontWeight: 700, color: 'var(--text-primary)', marginBottom: '6px' }}>
                  Registering With Your Verified Account Profile
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '6px', color: 'var(--text-secondary)' }}>
                  <span><strong>Name:</strong> {profile.name}</span>
                  <span><strong>USN:</strong> {profile.usn}</span>
                  <span><strong>Email:</strong> {profile.email}</span>
                  <span><strong>Dept / Year:</strong> {profile.department} ({profile.academic_year || '—'})</span>
                </div>
              </div>
            )}

            {selectedActivity.events?.length > 0 && (
              <div>
                <div style={{ fontWeight: 700, fontSize: '13px', marginBottom: '6px' }}>
                  Included Sub-Events ({selectedActivity.events.length})
                </div>
                <div style={{ display: 'grid', gap: '8px' }}>
                  {selectedActivity.events.map((evt) => (
                    <div key={evt.id} style={{ padding: '8px 12px', borderRadius: '6px', backgroundColor: 'var(--bg-surface-hover)', fontSize: '12px' }}>
                      <strong>{evt.name}</strong> {evt.date ? `• ${evt.date}` : ''} {evt.venue ? `@ ${evt.venue}` : ''}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>
    </motion.div>
  );
};
