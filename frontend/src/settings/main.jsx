import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import Settings from "./Settings.jsx";
import "../overlay/index.css"; // shares the Tailwind base/utilities layer

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <Settings />
  </StrictMode>
);
