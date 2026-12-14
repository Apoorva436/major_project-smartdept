import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { workflowApi } from '../api/client';
import { evaluateWorkflow } from '../data/workflowEngineData';
import { useAuth } from './AuthContext';

const WorkflowContext = createContext();

export const WorkflowProvider = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const [rules, setRules] = useState([]);
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(false);

  const refreshWorkflow = useCallback(async () => {
    if (!isAuthenticated) {
      setRules([]);
      setRequests([]);
      return;
    }
    setLoading(true);
    try {
      const [rulesData, reqData] = await Promise.all([
        workflowApi.listRules(),
        workflowApi.listRequests(),
      ]);
      setRules(Array.isArray(rulesData) ? rulesData : []);
      setRequests(Array.isArray(reqData) ? reqData : []);
    } catch (err) {
      console.error('Failed to load workflow state from PostgreSQL:', err);
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    refreshWorkflow();
  }, [refreshWorkflow]);

  const toggleRule = async (ruleId) => {
    const target = rules.find((r) => r.id === ruleId);
    if (!target) return;
    const updated = await workflowApi.updateRule(ruleId, { enabled: !target.enabled });
    setRules((prev) => prev.map((r) => (r.id === ruleId ? updated : r)));
  };

  const addRule = async (newRule) => {
    const created = await workflowApi.createRule(newRule);
    setRules((prev) => [created, ...prev]);
    return created;
  };

  const deleteRule = async (ruleId) => {
    await workflowApi.deleteRule(ruleId);
    setRules((prev) => prev.filter((r) => r.id !== ruleId));
  };

  const resetRules = async () => {
    const defaults = await workflowApi.resetRules();
    setRules(defaults);
  };

  const approveRequest = async (requestId, comments = '') => {
    const updated = await workflowApi.actionRequest(requestId, 'approve', comments);
    setRequests((prev) => prev.map((r) => (r.id === requestId ? updated : r)));
    return updated;
  };

  const rejectRequest = async (requestId, comments = 'Declined during review.') => {
    const updated = await workflowApi.actionRequest(requestId, 'reject', comments);
    setRequests((prev) => prev.map((r) => (r.id === requestId ? updated : r)));
    return updated;
  };

  const requestChanges = async (requestId, comments = 'Modifications requested.') => {
    const updated = await workflowApi.actionRequest(requestId, 'changes', comments);
    setRequests((prev) => prev.map((r) => (r.id === requestId ? updated : r)));
    return updated;
  };

  return (
    <WorkflowContext.Provider
      value={{
        rules,
        requests,
        loading,
        refreshWorkflow,
        toggleRule,
        addRule,
        deleteRule,
        resetRules,
        approveRequest,
        rejectRequest,
        requestChanges,
        evaluateActivityWorkflow: (activity) => evaluateWorkflow(activity, rules),
      }}
    >
      {children}
    </WorkflowContext.Provider>
  );
};

export const useWorkflow = () => useContext(WorkflowContext);
