// Node may report a passing file with no tests. Require the child's own summary.
export default async function* report(events) {
  const cases = [];
  let summary = null;
  let output = "";
  for await (const { type, data } of events) {
    if (type === "test:summary" && data.file) summary = data.counts;
    if (type === "test:stderr" || type === "test:stdout")
      output = (output + data.message).slice(-1500);
    if (type !== "test:pass" && type !== "test:fail") continue;
    const error = data.details?.error;
    cases.push({
      name: data.name.slice(0, 200), line: data.line || 1,
      status: data.skip || data.todo ? "skipped" : type.slice(5),
      error: String(error?.cause?.message || error?.message || "").slice(0, 600)
    });
  }
  yield JSON.stringify({ cases, summary, output });
}
