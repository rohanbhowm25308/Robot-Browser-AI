"""Offline regression checks: python -m unittest test_busted_checks_unit -v"""
import io
import time
import unittest
import pandas as pd
from openpyxl import Workbook
import busted_checks as b

class BustedChecks(unittest.TestCase):
    def states(self,df):
        c,i=b.analyze_df(df); return {v['name']:v['status'] for v in c},i
    def test_known_arithmetic_error_and_fix(self):
        df=pd.DataFrame({'Quantity':[5,2], 'Unit Price':[200,10], 'Total':[1500,20]})
        st,issues=self.states(df); self.assertEqual(st['Arithmetic: Quantity x Unit Price = Total'],'red')
        fixes=[i['fix'] for i in issues if i['fix']]; self.assertEqual(fixes,[{'row':0,'column':'Total','value':1000.0}])
        df.at[0,'Total']=1000; self.assertEqual(self.states(df)[0]['Arithmetic: Quantity x Unit Price = Total'],'green')
    def test_missing_operands_are_not_verified(self):
        st,i=self.states(pd.DataFrame({'Quantity':[2,'?'], 'Unit Price':[10,10], 'Total':[20,'']})); self.assertEqual(st['Arithmetic: Quantity x Unit Price = Total'],'gray'); self.assertFalse(any(x['fix'] for x in i))
    def test_tax_and_discount_prevent_false_mismatch(self):
        st,i=self.states(pd.DataFrame({'Quantity':[2], 'Unit Price':[10], 'GST':[2], 'Total':[22]})); self.assertEqual(st['Arithmetic check'],'gray'); self.assertFalse(any(x['status']=='red' for x in i))
    def test_total_only_additive_columns(self):
        st,i=self.states(pd.DataFrame({'Item':['a','b','Total'],'ID':[10,20,100],'Unit Price':[5,5,8],'Amount':[10,20,99]})); self.assertEqual(st['Total row equals column sums'],'red'); self.assertEqual([x['fix']['column'] for x in i if x['fix']],['Amount'])
    def test_summary_not_treated_as_detail(self):
        st,i=self.states(pd.DataFrame({'Item':['a','b','Total'],'Quantity':[2,3,5],'Unit Price':[10,10,''],'Total':[20,30,50]})); self.assertEqual(st['Arithmetic: Quantity x Unit Price = Total'],'green'); self.assertEqual(st['Total row equals column sums'],'green')
    def test_invalid_dates_and_negative_flagged(self):
        st,i=self.states(pd.DataFrame({'Date':['2025-01-01','nonsense'],'Amount':[20,-30]})); self.assertEqual(st["Dates in 'Date'"],'yellow'); self.assertEqual(st['Negative values'],'yellow')
    def test_empty_is_inconclusive(self):
        c,i=b.analyze_df(pd.DataFrame(columns=['Quantity','Total'])); self.assertIsNone(b.score(c))
    def test_formula_and_hidden_sheet_metadata(self):
        w=Workbook(); w.active['A1']='=SUM(1,2)'; w.create_sheet('Hidden').sheet_state='hidden'; f=io.BytesIO(); w.save(f); st={x['name']:x['status'] for x in b.xlsx_extra(f.getvalue())}; self.assertEqual(st['Formulas'],'yellow'); self.assertEqual(st['Hidden sheets / rows / columns'],'yellow')
    def review(self,quote='The tower stands 330 metres tall.',status='supported',source_id='1-1',fetch=True,claim_quote='The tower stands 330 metres tall.'):
        calls=[]
        def ask(messages):
            calls.append(messages)
            return {'claims':[{'claim':'The tower is 330 metres tall','quote':claim_quote,'query':'tower height metres'}]} if len(calls)==1 else {'results':[{'id':1,'status':status,'quote':quote,'source_id':source_id,'explanation':'Compare source.'}]}
        c,i=b.review_text('The tower stands 330 metres tall.',ask,lambda q,n:[{'url':'https://example.org'}],lambda u,q:{'url':u,'title':'Tower facts','text':'The tower stands 330 metres tall.'} if fetch else None); return c,i,calls
    def test_two_model_calls_and_source_quote(self):
        c,i,calls=self.review(); self.assertEqual(len(calls),2); self.assertEqual(c[-1]['status'],'green'); self.assertEqual(c[-1]['sources'][0]['url'],'https://example.org')
    def test_hallucinated_quote_not_verified(self):
        for kwargs in ({'quote':'Invented evidence not on the page.'},{'source_id':'2-1'},{'fetch':False}):
            c,i,calls=self.review(**kwargs); self.assertEqual(c[-1]['status'],'gray')
    def test_hallucinated_document_claim_skips_search(self):
        c,i,calls=self.review(claim_quote='The tower is on Mars.'); self.assertEqual(len(calls),1); self.assertEqual(c[-1]['status'],'gray')
    def test_web_contradiction_not_confirmed_fraud(self):
        c,i,calls=self.review(status='contradicted'); self.assertEqual(c[-1]['status'],'yellow')
    def test_no_text_or_model(self):
        for text,avail in [('',True),('text',False)]:
            c,i=b.review_text(text,None,None,None,available=avail); self.assertEqual(c[-1]['status'],'gray')
    def test_model_failure_is_inconclusive(self):
        def fail(*args): raise TimeoutError()
        c,i=b.review_text('Public fact.',fail,None,None); self.assertEqual(c[-1]['status'],'gray')
if __name__=='__main__': unittest.main()
