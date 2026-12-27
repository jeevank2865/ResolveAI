import io
import json
import os
import unittest
import zipfile
from unittest.mock import patch
from .engine import investigate, verify_findings
from .ingestion import extract, chunks
from .providers import generate, ProviderError
from .retrieval import search, corpus
from .runbooks import documents
from .evaluate import evaluate

class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.docs = documents()
        self.records=[dict(id="t1",service="payment",kind="log",message="HTTP 500 after rollout",timestamp="2026-01-01T12:00:00Z"),
            dict(id="t2",service="payment",kind="metric",message="latency_ms",value=800,timestamp="2026-01-01T12:00:01Z")]
    def test_citations(self):
        result = investigate("payment HTTP 500 rollout",self.records,self.docs)
        self.assertEqual(result["hypotheses"][0]["service"],"payment")
        self.assertEqual(result["provider"],"offline")
        self.assertIn("[E1]",result["answer"])
        self.assertTrue(all(c["source_id"] in {d["id"] for d in [*self.records,*self.docs]} for c in result["citations"]))
    def test_no_relevant_evidence(self):
        self.assertFalse(investigate("zzyzx",[],self.docs)["citations"])
    def test_project_scope(self):
        self.assertEqual(investigate("system details",[],[])["citations"],[])
    def test_validation(self):
        with self.assertRaises(ValueError):
            investigate("",[],[])
    def test_verification(self):
        cit=[dict(id="E1",excerpt="service failed at 13:10")]
        self.assertEqual(verify_findings([dict(citation="E1",quote="service failed"),dict(citation="E2",quote="service failed"),dict(citation="E1",quote="caused by release")],cit),["service failed [E1]"])
    def test_provider_fallback(self):
        with patch("rag.engine.generate",side_effect=ProviderError("Provider unavailable")):
            result=investigate("memory",[],self.docs,provider="ollama")
            self.assertEqual(result["provider"],"offline")
            self.assertIn("Provider unavailable"," ".join(result["uncertainties"]))
    def test_explicit_extractive(self):
        with patch.dict(os.environ,{"RESOLVEAI_LLM_PROVIDER":"openai"}), patch("rag.engine.generate") as model:
            investigate("memory",[],self.docs,provider="extractive")
            model.assert_not_called()
    def test_external_opt_in(self):
        with patch.dict(os.environ,{"RESOLVEAI_ALLOW_EXTERNAL_LLM":"0"}),self.assertRaises(ProviderError):
            generate("openai","question",[])
    def test_graph_neighbors(self):
        result = search("rollout",corpus(self.records,[]),"graph",5)
        self.assertEqual([p["source_id"] for p in result],["t1","t2"])
    def test_filter(self):
        self.assertEqual(search("rollout",corpus(self.records,self.docs),service="loans"),[])
    def test_chunks_cover_text(self):
        t=" ".join(f"line{i}" for i in range(600))
        cc=list(chunks(t,200,24))
        self.assertGreater(len(cc),5)
        self.assertTrue(all(c in t and len(c)<=200 for c in cc))
        self.assertTrue(all(any(w in c for c in cc) for w in t.split()))
    def test_extract_redaction(self):
        d=extract("a.json", b'{"password":"hidden-pass","note":"retry later"}')
        self.assertNotIn("hidden-pass",d["text"])
        self.assertIn("retry later",d["text"])
    def test_docx(self):
        out=io.BytesIO()
        with zipfile.ZipFile(out,"w") as archive:
            archive.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>Hello</w:t></w:r></w:p></w:document>')
        self.assertEqual(extract("a.docx",out.getvalue())["text"],"Hello")
    def test_upload_limits(self):
        for name,data in (("a.bin",b"foo"),("a.txt",b""),("a.txt",b"a"*2_000_001)):
            with self.assertRaises(ValueError):
                extract(name,data)
    def test_benchmark(self):
        result=evaluate()
        self.assertEqual(result["queries"],12)
        self.assertGreater(result["results"]["hybrid"]["averages"]["recall_at_k"],0.65)

if __name__=="__main__":
    unittest.main()
