import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { ConversationAnalysisPage } from './pages/ConversationAnalysis';
import { ConversationHistoryPage } from './pages/ConversationHistory';
import { DetailedInvestigationPage } from './pages/DetailedInvestigationPage';
import { OverviewDashboard } from './pages/OverviewDashboard';
import { PerformanceBenchmarkPage } from './pages/PerformanceBenchmark';
import { PolicyManagementPage } from './pages/PolicyManagement';
import { ReportsExportsPage } from './pages/ReportsExports';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<OverviewDashboard />} />
          <Route path="/analyze" element={<ConversationAnalysisPage />} />
          <Route path="/history" element={<ConversationHistoryPage />} />
          <Route path="/conversations/:id" element={<DetailedInvestigationPage />} />
          <Route path="/policies" element={<PolicyManagementPage />} />
          <Route path="/benchmarks" element={<PerformanceBenchmarkPage />} />
          <Route path="/reports" element={<ReportsExportsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

export default App;
