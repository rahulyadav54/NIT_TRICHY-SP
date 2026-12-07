import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Plus, Trash2, Edit, Save, X, RefreshCw, AlertTriangle, CheckCircle2,
  ShieldAlert, Users, Building2, Wallet, ShieldCheck, LayoutList, BarChart3,
} from 'lucide-react';
import { valueWorkflowApi, adminApi, authApi } from '../../services/api';
import { queryKeys } from '../../config/queryKeys';
import { toast } from 'react-hot-toast';
import { formatCurrency } from '../../utils/format';
import { useAuth } from '../../context/AuthContext';

type Tab = 'categories' | 'committee' | 'estate' | 'grant';

interface ValueCategory {
  id: number;
  name: string;
  category_code: string;
  description?: string | null;
  procurement_id?: number | null;
  procurement_name?: string | null;
  min_amount: number;
  max_amount: number;
  is_gem: boolean;
  is_active: boolean;
  is_institution_wide: boolean;
  created_at?: string;
}

interface CommitteeDef {
  id: number;
  value_category_id: number;
  serial_number: number;
  role_label: string;
  group_key: string;
  is_mandatory: boolean;
  is_tsc_member: boolean;
  is_rc_only: boolean;
  is_rc_excluded: boolean;
  display_order: number;
  is_active: boolean;
  created_at?: string;
}

export const ValueWorkflowConfigPage: React.FC = () => {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<Tab>('categories');

  // ── Value Categories ──
  const [isCatModalOpen, setIsCatModalOpen] = useState(false);
  const [editingCat, setEditingCat] = useState<ValueCategory | null>(null);
  const [newCatName, setNewCatName] = useState('');
  const [newCatCode, setNewCatCode] = useState('');
  const [newCatDesc, setNewCatDesc] = useState('');
  const [newCatMin, setNewCatMin] = useState('');
  const [newCatMax, setNewCatMax] = useState('');
  const [newCatGem, setNewCatGem] = useState(false);
  const [newCatActive, setNewCatActive] = useState(true);
  const [newCatInstitutionWide, setNewCatInstitutionWide] = useState(true);

  const { data: valueCategories = [] } = useQuery<ValueCategory[]>({
    queryKey: queryKeys.admin.valueCategories,
    queryFn: () => valueWorkflowApi.listValueCategories().then(res => res.data),
  });

  const saveCatMutation = useMutation({
    mutationFn: (data: any) => editingCat
      ? valueWorkflowApi.updateValueCategory(editingCat.id, data)
      : valueWorkflowApi.createValueCategory(data),
    onSuccess: () => {
      toast.success(editingCat ? 'Value category updated' : 'Value category created');
      setIsCatModalOpen(false);
      setEditingCat(null);
      queryClient.invalidateQueries({ queryKey: queryKeys.admin.valueCategories });
      queryClient.invalidateQueries({ queryKey: queryKeys.admin.committeeDefinitions });
    },
    onError: (err: any) => toast.error(err.response?.data?.detail || 'Error saving value category'),
  });

  const deleteCatMutation = useMutation({
    mutationFn: (id: number) => valueWorkflowApi.deleteValueCategory(id),
    onSuccess: () => {
      toast.success('Value category deleted');
      queryClient.invalidateQueries({ queryKey: queryKeys.admin.valueCategories });
      queryClient.invalidateQueries({ queryKey: queryKeys.admin.committeeDefinitions });
    },
    onError: (err: any) => toast.error(err.response?.data?.detail || 'Cannot delete value category'),
  });

  const handleCatSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const data = {
      name: newCatName.trim(),
      category_code: newCatCode.trim().toUpperCase(),
      description: newCatDesc.trim() || null,
      min_amount: parseFloat(newCatMin) || 0,
      max_amount: parseFloat(newCatMax) || 0,
      is_gem: newCatGem,
      is_active: newCatActive,
      is_institution_wide: newCatInstitutionWide,
      procurement_id: null,
    };
    saveCatMutation.mutate(data);
  };

  // ── Committee Definitions ──
  const [selectedCatId, setSelectedCatId] = useState<number | null>(null);
  const [isDefModalOpen, setIsDefModalOpen] = useState(false);
  const [editingDef, setEditingDef] = useState<CommitteeDef | null>(null);
  const [newSerial, setNewSerial] = useState('');
  const [newRoleLabel, setNewRoleLabel] = useState('');
  const [newGroupKey, setNewGroupKey] = useState('');
  const [newIsMandatory, setNewIsMandatory] = useState(true);
  const [newIsTsc, setNewIsTsc] = useState(false);
  const [newIsRcOnly, setNewIsRcOnly] = useState(false);
  const [newIsRcExcluded, setNewIsRcExcluded] = useState(false);
  const [newDisplayOrder, setNewDisplayOrder] = useState('');
  const [newIsActive, setNewIsActive] = useState(true);

  const { data: committeeDefinitions = [] } = useQuery<CommitteeDef[]>({
    queryKey: queryKeys.admin.committeeDefinitions,
    queryFn: () => valueWorkflowApi.listCommitteeDefinitions().then(res => res.data),
  });

  const filteredDefs = committeeDefinitions.filter(
    d => selectedCatId === null || d.value_category_id === selectedCatId
  ).sort((a, b) => a.serial_number - b.serial_number);

  const catsForDef = valueCategories;

  const saveDefMutation = useMutation({
    mutationFn: (data: any) => editingDef
      ? valueWorkflowApi.updateCommitteeDefinition(editingDef.id, data)
      : valueWorkflowApi.createCommitteeDefinition(data),
    onSuccess: () => {
      toast.success(editingDef ? 'Committee definition updated' : 'Committee definition created');
      setIsDefModalOpen(false);
      setEditingDef(null);
      queryClient.invalidateQueries({ queryKey: queryKeys.admin.committeeDefinitions });
    },
    onError: (err: any) => toast.error(err.response?.data?.detail || 'Error saving committee definition'),
  });

  const deleteDefMutation = useMutation({
    mutationFn: (id: number) => valueWorkflowApi.deleteCommitteeDefinition(id),
    onSuccess: () => {
      toast.success('Committee definition deleted');
      queryClient.invalidateQueries({ queryKey: queryKeys.admin.committeeDefinitions });
    },
    onError: (err: any) => toast.error(err.response?.data?.detail || 'Cannot delete committee definition'),
  });

  const handleDefSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const data = {
      value_category_id: selectedCatId!,
      serial_number: parseInt(newSerial) || 0,
      role_label: newRoleLabel.trim(),
      group_key: newGroupKey.trim(),
      is_mandatory: newIsMandatory,
      is_tsc_member: newIsTsc,
      is_rc_only: newIsRcOnly,
      is_rc_excluded: newIsRcExcluded,
      display_order: parseInt(newDisplayOrder) || 0,
      is_active: newIsActive,
    };
    saveDefMutation.mutate(data);
  };

  // ── Estate Maintenance ──
  const { data: emCommittees = [] } = useQuery({
    queryKey: queryKeys.admin.estateMaintenanceCommittees,
    queryFn: () => adminApi.aaWorkflows().then(res => res.data),
  });

  const [isEmModalOpen, setIsEmModalOpen] = useState(false);
  const [newEmName, setNewEmName] = useState('');
  const [newEmMembers, setNewEmMembers] = useState<number[]>([]);

  const createEmMutation = useMutation({
    mutationFn: (data: { name: string; member_ids: number[]; purchase_request_id?: number }) =>
      valueWorkflowApi.createEstateMaintenanceCommittee(data),
    onSuccess: () => {
      toast.success('Estate Maintenance committee proposed');
      setIsEmModalOpen(false);
      queryClient.invalidateQueries({ queryKey: queryKeys.admin.estateMaintenanceCommittees });
    },
    onError: (err: any) => toast.error(err.response?.data?.detail || 'Error creating EM committee'),
  });

  const handleEmSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    createEmMutation.mutate({
      name: newEmName.trim(),
      member_ids: newEmMembers,
    });
  };

  // ── Student Welfare Grant ──
  const { data: grant } = useQuery({
    queryKey: queryKeys.admin.studentWelfareGrant,
    queryFn: () => valueWorkflowApi.getStudentWelfareGrant().then(res => res.data),
  });

  const catLabel = (code: string) => {
    const labels: Record<string, string> = {
      'CAT1-NG': 'Category 1 — Up to ₹1L Non-GeM',
      'CAT1-GEM': 'Category 1 — Up to ₹2L GeM',
      'CAT2-NG': 'Category 2 — Above ₹1L to ₹10L Non-GeM',
      'CAT2-GEM': 'Category 2 — Above ₹2L to ₹10L GeM',
      'CAT3': 'Category 3 — Above ₹10L to ₹30L',
      'CAT4': 'Category 4 — Above ₹30L',
    };
    return labels[code] || code;
  };

  const isAdmin = user?.role?.group_key === 'admin';

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="page-header">Value-Based Procurement Workflow</h1>
          <p className="page-subtitle">
            Configure NIT Trichy official value-based procurement categories, committee composition, and estate maintenance workflows.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => { if (isAdmin) setActiveTab('categories'); }}
            className={`px-4 py-2 text-sm font-semibold transition ${activeTab === 'categories' ? 'bg-[#1a3a6b] text-white' : 'bg-white text-slate-600 hover:bg-slate-50'}`}
          >
            Value Categories
          </button>
          <button
            onClick={() => { if (isAdmin) setActiveTab('committee'); }}
            className={`px-4 py-2 text-sm font-semibold transition ${activeTab === 'committee' ? 'bg-[#1a3a6b] text-white' : 'bg-white text-slate-600 hover:bg-slate-50'}`}
          >
            Committee Definitions
          </button>
          {isAdmin && (
            <>
              <button
                onClick={() => setActiveTab('estate')}
                className="px-4 py-2 text-sm font-semibold transition bg-white text-slate-600 hover:bg-slate-50"
              >
                Estate Maintenance
              </button>
              <button
                onClick={() => setActiveTab('grant')}
                className="px-4 py-2 text-sm font-semibold transition bg-white text-slate-600 hover:bg-slate-50"
              >
                Student Welfare Grant
              </button>
            </>
          )}
        </div>
      </div>

      {/* ───────────────────────────────────────────── */}
      {/* TAB: VALUE CATEGORIES */}
      {/* ───────────────────────────────────────────── */}
      {activeTab === 'categories' && (
        <div className="space-y-6">
          <div className="card p-6 bg-white border border-slate-200 shadow-sm rounded-xl">
            <div className="flex justify-between items-center mb-6">
              <div>
                <h3 className="text-lg font-bold text-slate-800">Procurement Value Thresholds</h3>
                <p className="text-slate-500 text-sm mt-0.5">
                  Define official NIT Trichy value categories. GeM thresholds are higher (₹2L vs ₹1L for Cat 1).
                </p>
              </div>
              {isAdmin && (
                <button
                  onClick={() => {
                    setEditingCat(null);
                    setNewCatName(''); setNewCatCode(''); setNewCatDesc('');
                    setNewCatMin(''); setNewCatMax(''); setNewCatGem(false);
                    setNewCatActive(true); setNewCatInstitutionWide(true);
                    setIsCatModalOpen(true);
                  }}
                  className="btn-primary flex items-center gap-1.5"
                >
                  <Plus size={16} /> Add Category
                </button>
              )}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="text-xs text-slate-500 uppercase border-b border-slate-200">
                    <th className="pb-3 font-semibold">Category</th>
                    <th className="pb-3 font-semibold text-right">Min Amount</th>
                    <th className="pb-3 font-semibold text-right">Max Amount</th>
                    <th className="pb-3 font-semibold">Proc. Method</th>
                    <th className="pb-3 font-semibold text-center">GeM</th>
                    <th className="pb-3 font-semibold text-center">Inst. Wide</th>
                    <th className="pb-3 font-semibold text-center">Status</th>
                    {isAdmin && <th className="pb-3 font-semibold text-right">Actions</th>}
                  </tr>
                </thead>
                <tbody>
                  {valueCategories.length === 0 ? (
                    <tr>
                      <td colSpan={isAdmin ? 8 : 7} className="p-4 text-center text-slate-400 italic">
                        No value categories defined.
                      </td>
                    </tr>
                  ) : (
                    valueCategories.map((cat) => (
                      <tr key={cat.id} className="border-b border-slate-100 hover:bg-slate-50 transition-colors">
                        <td className="py-3 font-medium text-slate-700">{catLabel(cat.category_code)}</td>
                        <td className="py-3 text-right text-slate-600">{formatCurrency(cat.min_amount)}</td>
                        <td className="py-3 text-right text-slate-600">{formatCurrency(cat.max_amount)}</td>
                        <td className="py-3 text-slate-600">{cat.procurement_name || 'Any'}</td>
                        <td className="py-3 text-center">
                          {cat.is_gem ? (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                              Yes
                            </span>
                          ) : (
                            <span className="text-xs text-slate-400">—</span>
                          )}
                        </td>
                        <td className="py-3 text-center">
                          {cat.is_institution_wide ? (
                            <span className="text-[10px] font-bold text-slate-600">Yes</span>
                          ) : (
                            <span className="text-xs text-slate-400">No</span>
                          )}
                        </td>
                        <td className="py-3 text-center">
                          <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-bold ${
                            cat.is_active ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-rose-50 text-rose-700 border border-rose-200'
                          }`}>
                            {cat.is_active ? 'Active' : 'Inactive'}
                          </span>
                        </td>
                        {isAdmin && (
                          <td className="py-3 text-right">
                            <div className="flex items-center justify-end gap-1">
                              <button
                                onClick={() => {
                                  setEditingCat(cat);
                                  setNewCatName(cat.name);
                                  setNewCatCode(cat.category_code);
                                  setNewCatDesc(cat.description || '');
                                  setNewCatMin(String(cat.min_amount));
                                  setNewCatMax(String(cat.max_amount));
                                  setNewCatGem(cat.is_gem);
                                  setNewCatActive(cat.is_active);
                                  setNewCatInstitutionWide(cat.is_institution_wide);
                                  setIsCatModalOpen(true);
                                }}
                                className="p-1.5 text-slate-400 hover:text-[#1a3a6b] title='Edit'"
                              >
                                <Edit size={16} />
                              </button>
                              <button
                                onClick={() => {
                                  if (confirm(`Delete value category "${cat.name}"? This will also remove its committee definitions.`)) {
                                    deleteCatMutation.mutate(cat.id);
                                  }
                                }}
                                className="p-1.5 text-slate-400 hover:text-rose-600"
                              >
                                <Trash2 size={16} />
                              </button>
                            </div>
                          </td>
                        )}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {isCatModalOpen && (
            <div className="fixed inset-0 z-50 flex items-center justify-center">
              <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-sm" onClick={() => setIsCatModalOpen(false)} />
              <div className="bg-white rounded-xl shadow-xl p-6 w-full max-w-md border border-slate-200">
                <div className="flex justify-between items-center mb-4">
                  <h3 className="text-lg font-bold text-slate-800">
                    {editingCat ? 'Edit Value Category' : 'Add Value Category'}
                  </h3>
                  <button onClick={() => setIsCatModalOpen(false)} className="text-slate-400 hover:text-slate-600">
                    <X size={20} />
                  </button>
                </div>
                <form onSubmit={handleCatSubmit} className="space-y-4">
                  <div>
                    <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Category Name</label>
                    <input
                      value={newCatName}
                      onChange={(e) => setNewCatName(e.target.value)}
                      placeholder="e.g. Category 3 — Above ₹10L to ₹30L"
                      className="input-field w-full"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Category Code</label>
                    <input
                      value={newCatCode}
                      onChange={(e) => setNewCatCode(e.target.value)}
                      placeholder="e.g. CAT3"
                      className="input-field w-full"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Description</label>
                    <input
                      value={newCatDesc}
                      onChange={(e) => setNewCatDesc(e.target.value)}
                      placeholder="Official description"
                      className="input-field w-full"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Min Amount (₹)</label>
                      <input
                        type="number"
                        value={newCatMin}
                        onChange={(e) => setNewCatMin(e.target.value)}
                        className="input-field w-full"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Max Amount (₹)</label>
                      <input
                        type="number"
                        value={newCatMax}
                        onChange={(e) => setNewCatMax(e.target.value)}
                        className="input-field w-full"
                      />
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <input
                      id="cat-gem"
                      type="checkbox"
                      checked={newCatGem}
                      onChange={(e) => setNewCatGem(e.target.checked)}
                      className="rounded text-[#1a3a6b] focus:ring-[#1a3a6b]"
                    />
                    <label htmlFor="cat-gem" className="text-xs font-medium text-slate-600">
                      GeM Procurement (higher thresholds)
                    </label>
                  </div>
                  <div className="flex items-center gap-2">
                    <input
                      id="cat-wide"
                      type="checkbox"
                      checked={newCatInstitutionWide}
                      onChange={(e) => setNewCatInstitutionWide(e.target.checked)}
                      className="rounded text-[#1a3a6b] focus:ring-[#1a3a6b]"
                    />
                    <label htmlFor="cat-wide" className="text-xs font-medium text-slate-600">
                      Institution-wide rule (default)
                    </label>
                  </div>
                  <div className="flex items-center gap-2">
                    <input
                      id="cat-active"
                      type="checkbox"
                      checked={newCatActive}
                      onChange={(e) => setNewCatActive(e.target.checked)}
                      className="rounded text-[#1a3a6b] focus:ring-[#1a3a6b]"
                    />
                    <label htmlFor="cat-active" className="text-xs font-medium text-slate-600">
                      Active
                    </label>
                  </div>
                  <div className="flex justify-end gap-2 pt-4 border-t border-slate-100">
                    <button
                      type="button"
                      onClick={() => setIsCatModalOpen(false)}
                      className="btn-secondary"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="btn-primary"
                    >
                      {editingCat ? 'Update' : 'Create'}
                    </button>
                  </div>
                </form>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ───────────────────────────────────────────── */}
      {/* TAB: COMMITTEE DEFINITIONS */}
      {/* ───────────────────────────────────────────── */}
      {activeTab === 'committee' && (
        <div className="space-y-6">
          <div className="card p-6 bg-white border border-slate-200 shadow-sm rounded-xl">
            <div className="flex justify-between items-center mb-6">
              <div>
                <h3 className="text-lg font-bold text-slate-800">Committee Composition by Category</h3>
                <p className="text-slate-500 text-sm mt-0.5">
                  Select a value category to view and configure its committee members (serial positions from NIT Trichy document).
                </p>
              </div>
              {isAdmin && selectedCatId && (
                <button
                  onClick={() => {
                    setEditingDef(null);
                    setNewSerial(''); setNewRoleLabel(''); setNewGroupKey('');
                    setNewIsMandatory(true); setNewIsTsc(false); setNewIsRcOnly(false);
                    setNewIsRcExcluded(false); setNewDisplayOrder(''); setNewIsActive(true);
                    setIsDefModalOpen(true);
                  }}
                  className="btn-primary flex items-center gap-1.5"
                >
                  <Plus size={16} /> Add Member
                </button>
              )}
            </div>

            <div className="mb-6">
              <label className="block text-sm font-medium text-slate-700 mb-2">Select Value Category</label>
              <select
                value={selectedCatId === null ? '' : String(selectedCatId)}
                onChange={(e) => setSelectedCatId(e.target.value === '' ? null : Number(e.target.value))}
                className="input-field w-full max-w-xs"
              >
                <option value="">Select a category</option>
                {catsForDef.map((cat) => (
                  <option key={cat.id} value={cat.id}>{catLabel(cat.category_code)}</option>
                ))}
              </select>
            </div>

            {selectedCatId && (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="text-xs text-slate-500 uppercase border-b border-slate-200">
                      <th className="pb-3 font-semibold text-center">Serial</th>
                      <th className="pb-3 font-semibold">Role / Position</th>
                      <th className="pb-3 font-semibold">Group Key</th>
                      <th className="pb-3 font-semibold text-center">Mandatory</th>
                      <th className="pb-3 font-semibold text-center">TSC Member</th>
                      <th className="pb-3 font-semibold text-center">R&C Only</th>
                      <th className="pb-3 font-semibold text-center">R&C Excluded</th>
                      <th className="pb-3 font-semibold text-center">Status</th>
                      {isAdmin && <th className="pb-3 font-semibold text-right">Actions</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {filteredDefs.length === 0 ? (
                      <tr>
                        <td colSpan={isAdmin ? 9 : 8} className="p-4 text-center text-slate-400 italic">
                          No committee members defined for this category.
                        </td>
                      </tr>
                    ) : (
                      filteredDefs.map((def) => (
                        <tr key={def.id} className="border-b border-slate-100 hover:bg-slate-50 transition-colors">
                          <td className="py-3 font-mono text-sm font-bold text-slate-700 text-center">{def.serial_number}</td>
                          <td className="py-3 font-medium text-slate-700">{def.role_label}</td>
                          <td className="py-3 text-slate-600">{def.group_key}</td>
                          <td className="py-3 text-center">
                            <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-bold ${
                              def.is_mandatory ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-rose-50 text-rose-700 border border-rose-200'
                            }`}>
                              {def.is_mandatory ? 'Yes' : 'No'}
                            </span>
                          </td>
                          <td className="py-3 text-center">
                            <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-bold ${
                              def.is_tsc_member ? 'bg-blue-50 text-blue-700 border border-blue-200' : 'bg-slate-100 text-slate-500 border border-slate-200'
                            }`}>
                              {def.is_tsc_member ? 'Yes' : 'No'}
                            </span>
                          </td>
                          <td className="py-3 text-center">
                            <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-bold ${
                              def.is_rc_only ? 'bg-amber-50 text-amber-700 border border-amber-200' : 'bg-slate-100 text-slate-500 border border-slate-200'
                            }`}>
                              {def.is_rc_only ? 'Yes' : 'No'}
                            </span>
                          </td>
                          <td className="py-3 text-center">
                            <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-bold ${
                              def.is_rc_excluded ? 'bg-rose-50 text-rose-700 border border-rose-200' : 'bg-slate-100 text-slate-500 border border-slate-200'
                            }`}>
                              {def.is_rc_excluded ? 'Yes' : 'No'}
                            </span>
                          </td>
                          <td className="py-3 text-center">
                            <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-bold ${
                              def.is_active ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-rose-50 text-rose-700 border border-rose-200'
                            }`}>
                              {def.is_active ? 'Active' : 'Inactive'}
                            </span>
                          </td>
                          {isAdmin && (
                            <td className="py-3 text-right">
                              <div className="flex items-center justify-end gap-1">
                                <button
                                  onClick={() => {
                                    setEditingDef(def);
                                    setNewSerial(String(def.serial_number));
                                    setNewRoleLabel(def.role_label);
                                    setNewGroupKey(def.group_key);
                                    setNewIsMandatory(def.is_mandatory);
                                    setNewIsTsc(def.is_tsc_member);
                                    setNewIsRcOnly(def.is_rc_only);
                                    setNewIsRcExcluded(def.is_rc_excluded);
                                    setNewDisplayOrder(String(def.display_order));
                                    setNewIsActive(def.is_active);
                                    setIsDefModalOpen(true);
                                  }}
                                  className="p-1.5 text-slate-400 hover:text-[#1a3a6b]"
                                >
                                  <Edit size={16} />
                                </button>
                                <button
                                  onClick={() => {
                                    if (confirm(`Remove committee member "${def.role_label}" (Serial ${def.serial_number})?`)) {
                                      deleteDefMutation.mutate(def.id);
                                    }
                                  }}
                                  className="p-1.5 text-slate-400 hover:text-rose-600"
                                >
                                  <Trash2 size={16} />
                                </button>
                              </div>
                            </td>
                          )}
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {isDefModalOpen && (
            <div className="fixed inset-0 z-50 flex items-center justify-center">
              <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-sm" onClick={() => setIsDefModalOpen(false)} />
              <div className="bg-white rounded-xl shadow-xl p-6 w-full max-w-md border border-slate-200">
                <div className="flex justify-between items-center mb-4">
                  <h3 className="text-lg font-bold text-slate-800">
                    {editingDef ? 'Edit Committee Member' : 'Add Committee Member'}
                  </h3>
                  <button onClick={() => setIsDefModalOpen(false)} className="text-slate-400 hover:text-slate-600">
                    <X size={20} />
                  </button>
                </div>
                <form onSubmit={handleDefSubmit} className="space-y-4">
                  <div>
                    <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Value Category</label>
                    <select
                      value={String(selectedCatId)}
                      onChange={(e) => setSelectedCatId(Number(e.target.value))}
                      disabled
                      className="input-field w-full bg-slate-50"
                    >
                      {catsForDef.map((cat) => (
                        <option key={cat.id} value={cat.id}>{catLabel(cat.category_code)}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Serial Number</label>
                    <input
                      type="number"
                      value={newSerial}
                      onChange={(e) => setNewSerial(e.target.value)}
                      placeholder="1-8 (per NIT Trichy document)"
                      className="input-field w-full"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Role / Position Label</label>
                    <input
                      value={newRoleLabel}
                      onChange={(e) => setNewRoleLabel(e.target.value)}
                      placeholder="e.g. HoD, PI, AR (S&P)"
                      className="input-field w-full"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Group Key</label>
                    <input
                      value={newGroupKey}
                      onChange={(e) => setNewGroupKey(e.target.value)}
                      placeholder="e.g. hod, faculty, verifier_sp, ia"
                      className="input-field w-full"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Display Order</label>
                      <input
                        type="number"
                        value={newDisplayOrder}
                        onChange={(e) => setNewDisplayOrder(e.target.value)}
                        className="input-field w-full"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="flex items-center gap-2">
                      <input
                        id="def-mandatory"
                        type="checkbox"
                        checked={newIsMandatory}
                        onChange={(e) => setNewIsMandatory(e.target.checked)}
                        className="rounded text-[#1a3a6b] focus:ring-[#1a3a6b]"
                      />
                      <label htmlFor="def-mandatory" className="text-xs font-medium text-slate-600">
                        Mandatory Member
                      </label>
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        id="def-tsc"
                        type="checkbox"
                        checked={newIsTsc}
                        onChange={(e) => setNewIsTsc(e.target.checked)}
                        className="rounded text-[#1a3a6b] focus:ring-[#1a3a6b]"
                      />
                      <label htmlFor="def-tsc" className="text-xs font-medium text-slate-600">
                        TSC Member (Serial 1-5)
                      </label>
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="flex items-center gap-2">
                      <input
                        id="def-rc-only"
                        type="checkbox"
                        checked={newIsRcOnly}
                        onChange={(e) => setNewIsRcOnly(e.target.checked)}
                        className="rounded text-[#1a3a6b] focus:ring-[#1a3a6b]"
                      />
                      <label htmlFor="def-rc-only" className="text-xs font-medium text-slate-600">
                        Research & Consultancy Only
                      </label>
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        id="def-rc-excluded"
                        type="checkbox"
                        checked={newIsRcExcluded}
                        onChange={(e) => setNewIsRcExcluded(e.target.checked)}
                        className="rounded text-[#1a3a6b] focus:ring-[#1a3a6b]"
                      />
                      <label htmlFor="def-rc-excluded" className="text-xs font-medium text-slate-600">
                        Excluded from R&C Cases
                      </label>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <input
                      id="def-active"
                      type="checkbox"
                      checked={newIsActive}
                      onChange={(e) => setNewIsActive(e.target.checked)}
                      className="rounded text-[#1a3a6b] focus:ring-[#1a3a6b]"
                    />
                    <label htmlFor="def-active" className="text-xs font-medium text-slate-600">
                      Active
                    </label>
                  </div>
                  <div className="flex justify-end gap-2 pt-4 border-t border-slate-100">
                    <button
                      type="button"
                      onClick={() => setIsDefModalOpen(false)}
                      className="btn-secondary"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="btn-primary"
                    >
                      {editingDef ? 'Update' : 'Create'}
                    </button>
                  </div>
                </form>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ───────────────────────────────────────────── */}
      {/* TAB: ESTATE MAINTENANCE */}
      {/* ───────────────────────────────────────────── */}
      {activeTab === 'estate' && (
        <div className="space-y-6">
          <div className="card p-6 bg-white border border-slate-200 shadow-sm rounded-xl">
            <div className="flex justify-between items-center mb-6">
              <div>
                <h3 className="text-lg font-bold text-slate-800">Estate Maintenance Committees</h3>
                <p className="text-slate-500 text-sm mt-0.5">
                  Per NIT Trichy document: "The Committee for tenders/works related to Estate Maintenance Department will be constituted by the Estate Maintenance Department with the approval of the Competent Authority."
                </p>
              </div>
              {isAdmin && (
                <button
                  onClick={() => {
                    setNewEmName(''); setNewEmMembers([]);
                    setIsEmModalOpen(true);
                  }}
                  className="btn-primary flex items-center gap-1.5"
                >
                  <Plus size={16} /> Propose Committee
                </button>
              )}
            </div>

            <div className="space-y-4">
              {emCommittees.length === 0 ? (
                <p className="text-slate-500 italic p-4 text-center border border-dashed border-slate-300 rounded">
                  No Estate Maintenance committees proposed yet.
                </p>
              ) : (
                emCommittees.map((emc: any) => (
                  <div key={emc.id} className="p-4 bg-slate-50 border border-slate-200 rounded-lg shadow-xs">
                    <div className="flex justify-between items-start mb-2">
                      <div>
                        <h4 className="font-bold text-slate-800">{emc.name}</h4>
                        <p className="text-xs text-slate-500">
                          Proposed by Estate Maintenance Dept • {emc.is_approved ? 'Approved by Competent Authority' : 'Pending Approval'}
                        </p>
                      </div>
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-bold ${
                        emc.is_approved ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-amber-50 text-amber-700 border border-amber-200'
                      }`}>
                        {emc.is_approved ? 'Approved' : 'Pending'}
                      </span>
                    </div>
                    <div className="text-xs text-slate-600 mt-2">
                      Members: {Array.isArray(emc.member_ids) ? emc.member_ids.length : 0} users
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {isEmModalOpen && (
            <div className="fixed inset-0 z-50 flex items-center justify-center">
              <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-sm" onClick={() => setIsEmModalOpen(false)} />
              <div className="bg-white rounded-xl shadow-xl p-6 w-full max-w-md border border-slate-200">
                <div className="flex justify-between items-center mb-4">
                  <h3 className="text-lg font-bold text-slate-800">Propose Estate Maintenance Committee</h3>
                  <button onClick={() => setIsEmModalOpen(false)} className="text-slate-400 hover:text-slate-600">
                    <X size={20} />
                  </button>
                </div>
                <form onSubmit={handleEmSubmit} className="space-y-4">
                  <div>
                    <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Committee Name</label>
                    <input
                      value={newEmName}
                      onChange={(e) => setNewEmName(e.target.value)}
                      placeholder="e.g. Estate Maintenance Tender Committee - Civil Works"
                      className="input-field w-full"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-600 uppercase mb-1">Committee Members (User IDs)</label>
                    <input
                      value={newEmMembers.join(',')}
                      onChange={(e) => setNewEmMembers(e.target.value.split(',').map(s => Number(s.trim())).filter(n => !isNaN(n)))}
                      placeholder="e.g. 5, 12, 18"
                      className="input-field w-full"
                    />
                    <p className="text-[10px] text-slate-400 mt-1">
                      Enter user IDs separated by commas. The Competent Authority will approve this committee.
                    </p>
                  </div>
                  <div className="flex justify-end gap-2 pt-4 border-t border-slate-100">
                    <button
                      type="button"
                      onClick={() => setIsEmModalOpen(false)}
                      className="btn-secondary"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="btn-primary"
                    >
                      Propose Committee
                    </button>
                  </div>
                </form>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ───────────────────────────────────────────── */}
      {/* TAB: STUDENT WELFARE GRANT */}
      {/* ───────────────────────────────────────────── */}
      {activeTab === 'grant' && (
        <div className="space-y-6">
          <div className="card p-6 bg-white border border-slate-200 shadow-sm rounded-xl">
            <div className="flex justify-between items-center mb-6">
              <div>
                <h3 className="text-lg font-bold text-slate-800">Government Student Welfare Grant</h3>
                <p className="text-slate-500 text-sm mt-0.5">
                  Dedicated grant of ₹1 crore. Multiple Purchase Requests draw from this fund independently.
                </p>
              </div>
              <RefreshCw
                onClick={() => queryClient.invalidateQueries({ queryKey: queryKeys.admin.studentWelfareGrant })}
                className="w-5 h-5 text-slate-400 hover:text-[#1a3a6b] cursor-pointer transition-transform duration-300"
              />
            </div>

            {grant ? (
              <>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                  <div className="p-4 bg-slate-50 border border-slate-200 rounded-lg">
                    <p className="text-xs text-slate-500 uppercase font-bold">Total Grant</p>
                    <p className="text-2xl font-bold text-slate-800">{formatCurrency(grant.total_amount)}</p>
                  </div>
                  <div className="p-4 bg-blue-50 border border-blue-200 rounded-lg">
                    <p className="text-xs text-blue-600 uppercase font-bold">Committed</p>
                    <p className="text-2xl font-bold text-blue-800">{formatCurrency(grant.committed_amount)}</p>
                  </div>
                  <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-lg">
                    <p className="text-xs text-emerald-600 uppercase font-bold">Available</p>
                    <p className="text-2xl font-bold text-emerald-800">{formatCurrency(grant.available_amount)}</p>
                  </div>
                </div>
                <div className="mt-6 p-4 bg-slate-50 border border-slate-200 rounded-lg">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="text-xs text-slate-500 uppercase border-b border-slate-200">
                        <th className="pb-3 font-semibold">Metric</th>
                        <th className="pb-3 font-semibold text-right">Amount</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr className="border-b border-slate-100">
                        <td className="py-3 text-slate-600">Total Grant</td>
                        <td className="py-3 text-right font-medium">{formatCurrency(grant.total_amount)}</td>
                      </tr>
                      <tr className="border-b border-slate-100">
                        <td className="py-3 text-slate-600">Committed (locked on PR submission)</td>
                        <td className="py-3 text-right font-medium text-blue-600">{formatCurrency(grant.committed_amount)}</td>
                      </tr>
                      <tr className="border-b border-slate-100">
                        <td className="py-3 text-slate-600">Utilized (deducted at PO stage)</td>
                        <td className="py-3 text-right font-medium text-emerald-600">{formatCurrency(grant.utilized_amount)}</td>
                      </tr>
                      <tr className="border-b border-slate-100">
                        <td className="py-3 text-slate-600">Available</td>
                        <td className="py-3 text-right font-bold text-emerald-700">{formatCurrency(grant.available_amount)}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <div className="p-8 text-center text-slate-400 italic">
                Student Welfare Grant not configured. Seed the database first.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};