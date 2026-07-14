import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import { LandingPage } from "./components/LandingPage";
import { ClassroomPage } from "./components/ClassroomPage";
import { PreConferencePage } from "./components/PreConferencePage";
import { AnimationTestPage } from "./components/AnimationTestPage";
import { ChatProvider } from "./hooks/useChat";

function App() {
  return (
    <ChatProvider>
      <Router>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/pre-conference" element={<PreConferencePage />} />
          <Route path="/classroom" element={<ClassroomPage />} />
          <Route path="/animation-test" element={<AnimationTestPage />} />
        </Routes>
      </Router>
    </ChatProvider>
  );
}

export default App;
