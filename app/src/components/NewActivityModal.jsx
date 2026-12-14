import React, { useState, useEffect } from 'react';
import { Modal } from './ui/Modal';
import { Button } from './ui/Button';
import { Input } from './ui/Input';
import { Sparkles, Calendar, DollarSign, Users, MapPin } from 'lucide-react';
import { activitiesApi } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { useDashboard } from '../contexts/DashboardContext';
import { useWorkflow } from '../contexts/WorkflowContext';

export const NewActivityModal = ({ isOpen, onClose, onCreated }) => {
  const { user } = useAuth();
  const { directory, refreshDashboard } = useDashboard();
  const { refreshWorkflow } = useWorkflow();

  const deptList = directory?.departments || [];
  const facultyList = directory?.faculty || [];

  const [formData, setFormData] = useState({
    title: '',
    department: user?.department || 'Computer Science and Engineering',
    category: 'Workshop',
    date: '2026-09-15',
    venue: 'CSE Seminar Hall 1',
    estimatedBudget: 3500,
    maxParticipants: 150,
    coordinator: user?.name || '',
    coordinatorEmail: user?.email || '',
  });

  useEffect(() => {
    if (isOpen && user) {
      setFormData((prev) => ({
        ...prev,
        department: prev.department || user.department || deptList[0]?.name || 'Computer Science and Engineering',
        coordinator: prev.coordinator || user.name || '',
        coordinatorEmail: prev.coordinatorEmail || user.email || '',
      }));
    }
  }, [isOpen, user]);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.title.trim()) return;
    setIsSubmitting(true);
    setError('');

    try {
      const created = await activitiesApi.create({
        title: formData.title.trim(),
        department: formData.department,
        category: formData.category,
        date: formData.date,
        venue: formData.venue,
        estimatedBudget: parseInt(formData.estimatedBudget, 10) || 0,
        maxParticipants: parseInt(formData.maxParticipants, 10) || 100,
        coordinator: formData.coordinator,
        coordinatorEmail: formData.coordinatorEmail,
      });
      await Promise.all([refreshDashboard(), refreshWorkflow()]);
      if (onCreated) onCreated(created);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to create activity in PostgreSQL.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Create Department Activity"
      subtitle="Saved directly to PostgreSQL & routed through workflow approval rules"
      maxWidth="580px"
      footer={
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '4px', fontSize: '11px', color: 'var(--text-muted)' }}>
            <Sparkles size={13} color="#8B5CF6" />
            <span>PostgreSQL persistence active</span>
          </div>
          <div style={{ display: 'flex', gap: '8px' }}>
            <Button variant="secondary" size="sm" onClick={onClose} disabled={isSubmitting}>
              Cancel
            </Button>
            <Button variant="primary" size="sm" onClick={handleSubmit} disabled={isSubmitting || !formData.title}>
              {isSubmitting ? 'Saving to DB...' : 'Submit Request'}
            </Button>
          </div>
        </div>
      }
    >
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
        {error && (
          <div style={{ padding: '8px 12px', borderRadius: '6px', backgroundColor: 'rgba(239,68,68,0.1)', color: '#B91C1C', fontSize: '12px' }}>
            {error}
          </div>
        )}

        <Input
          label="Activity Title *"
          placeholder="e.g. International AI & Robotics Summit 2026"
          value={formData.title}
          onChange={(e) => setFormData({ ...formData, title: e.target.value })}
          required
        />

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
          <div className="form-group">
            <label className="form-label">Activity Type</label>
            <select
              className="form-input"
              value={formData.category}
              onChange={(e) => setFormData({ ...formData, category: e.target.value })}
            >
              <option value="Workshop">Hands-on Workshop</option>
              <option value="Cultural Activities">Cultural Activities</option>
              <option value="Hackathon">Hackathon</option>
              <option value="Guest Lecture">Guest Lecture / Seminar</option>
              <option value="Industrial Visit">Industrial Visit</option>
              <option value="Training Program">Training Program</option>
            </select>
          </div>

          <div className="form-group">
            <label className="form-label">Department</label>
            <select
              className="form-input"
              value={formData.department}
              onChange={(e) => setFormData({ ...formData, department: e.target.value })}
            >
              {(deptList.length > 0 ? deptList : [
                { id: 'DEPT-CSE', name: 'Computer Science and Engineering' },
              ]).map((d) => (
                <option key={d.id} value={d.name}>{d.name}</option>
              ))}
            </select>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
          <Input
            label="Date of Event"
            type="date"
            icon={<Calendar size={14} />}
            value={formData.date}
            onChange={(e) => setFormData({ ...formData, date: e.target.value })}
          />

          <Input
            label="Venue / Hall"
            icon={<MapPin size={14} />}
            placeholder="e.g. CSE Seminar Hall 1"
            value={formData.venue}
            onChange={(e) => setFormData({ ...formData, venue: e.target.value })}
          />
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
          <Input
            label="Estimated Budget (₹)"
            icon={<DollarSign size={14} />}
            type="number"
            value={formData.estimatedBudget}
            onChange={(e) => setFormData({ ...formData, estimatedBudget: e.target.value })}
          />

          <Input
            label="Expected Participants"
            icon={<Users size={14} />}
            type="number"
            value={formData.maxParticipants}
            onChange={(e) => setFormData({ ...formData, maxParticipants: e.target.value })}
          />
        </div>

        <div className="form-group">
          <label className="form-label">Faculty Coordinator / Lead</label>
          <select
            className="form-input"
            value={formData.coordinator}
            onChange={(e) => {
              const fac = facultyList.find((f) => f.name === e.target.value);
              setFormData({
                ...formData,
                coordinator: e.target.value,
                coordinatorEmail: fac?.email || formData.coordinatorEmail,
              });
            }}
          >
            {facultyList.map((f) => (
              <option key={f.id} value={f.name}>
                {f.name} ({f.designation})
              </option>
            ))}
            {facultyList.length === 0 && user && (
              <option value={user.name}>{user.name}</option>
            )}
          </select>
        </div>
      </form>
    </Modal>
  );
};
