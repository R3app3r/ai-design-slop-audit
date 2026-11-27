import { Sparkles } from "lucide-react";

const features = [
  { icon: "zap", title: "Fast", description: "Ships quickly." },
  { icon: "lock", title: "Secure", description: "Locked down." },
  { icon: "heart", title: "Simple", description: "Easy to learn." },
];

export default function FeatureGrid() {
  return (
    <section>
      <span className="rounded-full border px-3 py-1 text-xs">Beta</span>
      <h2>Everything you need.</h2>
      <Sparkles className="h-4 w-4" /> ✨
      <motion.div initial={{ opacity: 0 }} whileInView={{ opacity: 1 }}>Hello there.</motion.div>
    </section>
  );
}
