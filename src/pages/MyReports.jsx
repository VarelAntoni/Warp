// src/pages/MyReports.jsx
import React, { useState, useEffect, useMemo } from 'react';
import { Link } from 'react-router-dom';
import { supabase } from '../supabase';
import { useAuth } from '../context/AuthContext';
import Navbar from '../components/Navbar';

const STATUS_BADGE = {
    Selesai: 'bg-emerald-100 text-emerald-800 border-emerald-200',
    Diproses: 'bg-amber-100 text-amber-800 border-amber-200',
    'Menunggu Verifikasi': 'bg-rose-100 text-rose-800 border-rose-200',
};

const DAMAGE_BADGE = {
    Ringan: 'bg-sky-500/90 text-white',
    Sedang: 'bg-amber-500/90 text-white',
    Berat: 'bg-red-600/90 text-white',
    'Tidak ada kerusakan': 'bg-slate-600/90 text-white',
};

const FILTER_TABS = ['Semua', 'Menunggu Verifikasi', 'Diproses', 'Selesai'];

const ReportCard = ({ report }) => {
    const statusClass =
        STATUS_BADGE[report.status] || 'bg-slate-100 text-slate-700 border-slate-200';
    const damageClass = DAMAGE_BADGE[report.damage_level];
    const dateLabel = report.event_date
        ? new Date(report.event_date).toLocaleDateString('id-ID', {
              day: 'numeric',
              month: 'short',
              year: 'numeric',
          })
        : '-';

    return (
        <Link to={`/laporan/${report.id}`} className="block group h-full">
            <article className="bg-white rounded-2xl border border-slate-200/80 shadow-sm hover:shadow-xl hover:-translate-y-1 transition-all duration-300 overflow-hidden flex flex-col h-full">
                <div className="relative h-52 overflow-hidden bg-slate-100">
                    <img
                        src={report.image_url}
                        alt={report.title}
                        className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-black/15 to-transparent" />

                    <div className="absolute top-3 right-3 flex flex-wrap gap-2 justify-end">
                        {report.damage_level && damageClass && (
                            <span
                                className={`px-2.5 py-1 text-xs font-semibold rounded-full backdrop-blur-sm shadow-sm ${damageClass}`}
                            >
                                {report.damage_level}
                            </span>
                        )}
                    </div>

                    <div className="absolute bottom-3 left-3 right-3 flex items-center justify-between gap-2">
                        <span
                            className={`px-3 py-1 text-xs font-semibold rounded-full border ${statusClass}`}
                        >
                            {report.status}
                        </span>
                        <span className="text-xs text-white/90 font-medium bg-black/40 px-2.5 py-1 rounded-full backdrop-blur-sm">
                            {dateLabel}
                        </span>
                    </div>
                </div>

                <div className="p-5 flex-1 flex flex-col">
                    <h3 className="font-bold text-lg text-slate-900 mb-2 line-clamp-1 group-hover:text-cyan-700 transition-colors">
                        {report.title}
                    </h3>
                    <p className="text-slate-600 text-sm leading-relaxed line-clamp-3 mb-4 flex-1">
                        {report.description || 'Tidak ada deskripsi laporan.'}
                    </p>

                    <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs font-semibold text-cyan-700">
                        <span>Lihat Detail Laporan</span>
                        <svg
                            className="w-4 h-4 transform group-hover:translate-x-1 transition-transform"
                            fill="none"
                            stroke="currentColor"
                            viewBox="0 0 24 24"
                        >
                            <path
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                strokeWidth={2}
                                d="M14 5l7 7m0 0l-7 7m7-7H3"
                            />
                        </svg>
                    </div>
                </div>
            </article>
        </Link>
    );
};

const MyReports = () => {
    const [reports, setReports] = useState([]);
    const [loading, setLoading] = useState(true);
    const [activeFilter, setActiveFilter] = useState('Semua');
    const { currentUser } = useAuth();

    useEffect(() => {
        const fetchReports = async () => {
            if (!currentUser) {
                setLoading(false);
                return;
            }

            try {
                const { data, error } = await supabase
                    .from('reports')
                    .select('*')
                    .eq('user_id', currentUser.id)
                    .order('created_at', { ascending: false });

                if (error) throw error;
                if (data) setReports(data);
            } catch (error) {
                console.error('Error fetching user reports: ', error.message);
            } finally {
                setLoading(false);
            }
        };

        fetchReports();
    }, [currentUser]);

    const counts = useMemo(() => {
        const map = { Semua: reports.length };
        for (const tab of FILTER_TABS.slice(1)) {
            map[tab] = reports.filter((r) => r.status === tab).length;
        }
        return map;
    }, [reports]);

    const filteredReports = useMemo(() => {
        if (activeFilter === 'Semua') return reports;
        return reports.filter((r) => r.status === activeFilter);
    }, [reports, activeFilter]);

    return (
        <div className="bg-slate-50 min-h-screen flex flex-col">
            <Navbar />

            <header className="bg-gradient-to-b from-[#001722] to-[#00293C] text-white pt-28 pb-12">
                <div className="container mx-auto px-4 md:px-6 flex flex-col sm:flex-row sm:items-end justify-between gap-6">
                    <div>
                        <p className="text-cyan-400 text-xs font-semibold uppercase tracking-widest mb-2">
                            Riwayat Aduan Anda
                        </p>
                        <h1 className="text-3xl md:text-4xl font-bold tracking-tight">
                            Laporan Saya
                        </h1>
                        <p className="text-slate-300 text-sm md:text-base mt-2 max-w-xl">
                            Pantau status verifikasi dan hasil analisis AI dari setiap laporan
                            fasilitas umum yang Anda kirimkan.
                        </p>
                    </div>

                    <Link
                        to="/lapor"
                        className="inline-flex items-center justify-center gap-2 bg-cyan-500 hover:bg-cyan-400 text-[#001722] font-semibold px-5 py-3 rounded-xl shadow-lg shadow-cyan-500/20 transition-all shrink-0"
                    >
                        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                        </svg>
                        Buat Laporan Baru
                    </Link>
                </div>
            </header>

            <main className="container mx-auto px-4 md:px-6 py-8 flex-1">
                {!loading && reports.length > 0 && (
                    <div className="flex flex-wrap gap-2 mb-8">
                        {FILTER_TABS.map((tab) => {
                            const isActive = activeFilter === tab;
                            return (
                                <button
                                    key={tab}
                                    onClick={() => setActiveFilter(tab)}
                                    className={`px-4 py-2 rounded-full text-sm font-medium transition-all border ${
                                        isActive
                                            ? 'bg-[#001722] text-white border-[#001722] shadow-sm'
                                            : 'bg-white text-slate-600 border-slate-200 hover:border-cyan-400 hover:text-slate-900'
                                    }`}
                                >
                                    {tab}
                                    <span
                                        className={`ml-2 px-2 py-0.5 text-xs rounded-full ${
                                            isActive
                                                ? 'bg-cyan-500/20 text-cyan-300'
                                                : 'bg-slate-100 text-slate-600'
                                        }`}
                                    >
                                        {counts[tab] ?? 0}
                                    </span>
                                </button>
                            );
                        })}
                    </div>
                )}

                {loading ? (
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                        {[1, 2, 3].map((i) => (
                            <div
                                key={i}
                                className="bg-white rounded-2xl border border-slate-200 overflow-hidden animate-pulse"
                            >
                                <div className="h-52 bg-slate-200" />
                                <div className="p-5 space-y-3">
                                    <div className="h-5 bg-slate-200 rounded w-2/3" />
                                    <div className="h-4 bg-slate-200 rounded w-full" />
                                    <div className="h-4 bg-slate-200 rounded w-5/6" />
                                </div>
                            </div>
                        ))}
                    </div>
                ) : filteredReports.length > 0 ? (
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                        {filteredReports.map((report) => (
                            <ReportCard key={report.id} report={report} />
                        ))}
                    </div>
                ) : (
                    <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm text-center py-16 px-6 max-w-lg mx-auto my-8">
                        <div className="w-14 h-14 rounded-2xl bg-cyan-50 text-cyan-600 flex items-center justify-center mx-auto mb-4">
                            <svg className="w-7 h-7" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path
                                    strokeLinecap="round"
                                    strokeLinejoin="round"
                                    strokeWidth={1.8}
                                    d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                                />
                            </svg>
                        </div>
                        <h3 className="text-xl font-bold text-slate-800 mb-2">
                            {reports.length === 0
                                ? 'Belum ada laporan terkirim'
                                : `Tidak ada laporan "${activeFilter}"`}
                        </h3>
                        <p className="text-slate-500 text-sm mb-6">
                            {reports.length === 0
                                ? 'Laporkan kerusakan fasilitas umum di sekitar Anda agar segera ditangani.'
                                : 'Coba pilih filter status lain atau buat laporan baru.'}
                        </p>
                        {reports.length === 0 ? (
                            <Link
                                to="/lapor"
                                className="inline-flex items-center gap-2 bg-cyan-600 hover:bg-cyan-700 text-white font-semibold py-2.5 px-6 rounded-xl transition-colors"
                            >
                                Buat Laporan Pertama
                            </Link>
                        ) : (
                            <button
                                onClick={() => setActiveFilter('Semua')}
                                className="inline-flex items-center gap-2 bg-slate-900 hover:bg-slate-800 text-white font-semibold py-2.5 px-6 rounded-xl transition-colors"
                            >
                                Tampilkan Semua Laporan
                            </button>
                        )}
                    </div>
                )}
            </main>
        </div>
    );
};

export default MyReports;
